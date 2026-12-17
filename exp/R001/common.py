"""Shared frozen-feature, metadata and scoring utilities."""
from pathlib import Path
import numpy as np
import cv2,os,sys,torch,json,csv,gzip
from torch.nn import functional as F
from functools import lru_cache
from collections import defaultdict,Counter
from sklearn.linear_model import LogisticRegression
from sklearn.cluster import KMeans
from sklearn.metrics import confusion_matrix,f1_score
from encoder import models,build,encode,side
from data import FIVE,root,out
from stains import fit,synth,unit,rgb
from measure import table,batches,change_size
from probe import metrics,partition
from PIL import Image,ImageDraw
cv2.setNumThreads(1)
torch.set_num_threads(1)
R=Path('runs/R001')
six=['Ace','Ra','KU','HR','AML','MLL']
devices=[f'{m}_100X_C{c}' for m in 'HL' for c in '12']
segA=['WB','RG','D1','D2']
def source(d):
    p=[p.parent for p in R.glob(f'E*/*/{d}.ok') if p.parent.name.endswith(('-shared','-crop100','-crop40','-rgb','-parquet','-others','-fix'))]
    if d=='AML':p=[x for x in p if x.name.endswith('shared')]
    assert len(p)==1,(d,p)
    return p[0]
@lru_cache(3)
def meta(d):
    return json.loads((source(d)/f'{d}.json').read_text())
@lru_cache(4)
def imgs(d):
    return np.load(source(d)/f'{d}.npy',mmap_mode='r')
def get(d,idx):
    return torch.as_tensor(imgs(d)[idx],device='cuda')
def ids(d,split=None,which=None):
    return np.array([i for i,r in enumerate(meta(d)) if (split is None or r['split']==split)
                     and (which is None or which(r))],int)
def fiveids(d,s):
    return ids(d,s,lambda r:r['five']) if d in six else ids(d,s)
def labstats(x):
    a=x.cpu().numpy()
    labs=np.stack([cv2.cvtColor(i.astype('float32')/255,cv2.COLOR_RGB2LAB) for i in a])
    return np.concatenate([labs.mean((1,2)),labs.std((1,2))],1)
def prototype(d,idx):
    # Source domain references are constructed exclusively from training rows.
    assert all(meta(d)[i]['split']=='train' for i in idx)
    stats=[];ws=[];qs=[]
    for b in batches(idx,96 if d not in segA else 16):
        x=get(d,b)
        w,h=fit(x)
        ws.append(w.cpu().numpy());qs.append(torch.quantile(h,.99,dim=1).cpu().numpy())
        stats.append(labstats(x[:,::4,::4]))
    w=np.concatenate(ws);q=np.concatenate(qs);s=np.concatenate(stats)
    km=KMeans(n_clusters=3,n_init=5,random_state=61).fit(w.reshape(len(w),-1))
    wt=km.cluster_centers_[np.bincount(km.labels_).argmax()].reshape(3,3)
    wt/=np.linalg.norm(wt,axis=1,keepdims=True)
    return dict(w=wt,q=np.median(q,axis=0),lab=s.mean(0),Ws=w,Qs=q,stats=s,ids=idx)
def transfer(w,h,template,n,scale=True):
    target=torch.as_tensor(template['w'],device=w.device)
    if scale:
        ratio=torch.as_tensor(template['q'],device=w.device)/torch.quantile(h,.99,dim=1).clamp_min(.01)
        h=h*ratio[:,None]
    return synth(target.expand_as(w),h,n)
def features(net,d,idx,augment=None):
    buf=[]
    for b in batches(idx,160):
        x=get(d,b)
        if augment:x=augment(x,b)
        buf.append(encode(net,x).cpu().numpy())
    return np.concatenate(buf)
def norm(x):
    return x/np.maximum(1.e-9,np.linalg.norm(x,axis=1,keepdims=True))
def model_fit(x,y,train,val,log,tag,Cs=(.01,.1,1.,10.,100.)):
    best=(-1,None)
    for c in Cs:
        head=LogisticRegression(C=c,max_iter=1000,tol=1.e-4).fit(x[train],y[train])
        s=f1_score(y[val],head.predict(x[val]),average='macro',zero_division=0)
        log.append(dict(tag=tag,C=c,train=f1_score(y[train],head.predict(x[train]),average='macro'),val=s,steps=int(head.n_iter_.max())))
        if s>best[0]:best=(s,head)
    return best[1]
def knn(tx,ty,x,k,n):
    train=torch.as_tensor(norm(tx),device='cuda')
    y=torch.as_tensor(ty,device='cuda')
    scores=[]
    for b in batches(x,512):
        ids=(torch.as_tensor(norm(b),device='cuda')@train.T).topk(k,1).indices
        scores.append(F.one_hot(y[ids].long(),n).float().mean(1).cpu().numpy())
    return np.concatenate(scores)
def classmetrics(y,prob):
    p=prob.argmax(1);conf=prob.max(1)
    cm=confusion_matrix(y,p,labels=np.arange(prob.shape[1]))
    recall=cm.diagonal()/np.maximum(cm.sum(1),1)
    f=metrics(torch.from_numpy(cm))[1].numpy()
    acc=(p==y)
    bins=np.minimum((conf*15).astype(int),14)
    cal=[]
    for i in range(15):
        z=bins==i
        if z.any():cal.append([i,int(z.sum()),float(acc[z].mean()),float(conf[z].mean())])
    ece=sum(n*abs(a-b) for i,n,a,b in cal)/len(y)
    return dict(n=len(y),macro_f1=np.nanmean(f),weighted_f1=np.nansum(f*cm.sum(1))/len(y),accuracy=acc.mean(),
                bacc=recall[cm.sum(1)>0].mean(),ece=ece),cm,recall,f,cal
def scores(path,tag,labels,idx,y,prob):
    path.mkdir(exist_ok=True,parents=True)
    stats,cm,recall,f,cal=classmetrics(y,prob)
    p=prob.argmax(1)
    loss=-np.log(np.maximum(1.e-30,prob[np.arange(len(y)),y]))
    with gzip.open(path/(tag+'.csv.gz'),'wt',compresslevel=1) as g:
        a=csv.writer(g);a.writerow(['index','label','pred','confidence','loss'])
        a.writerows(zip(idx,y,p,prob.max(1),loss))
    (path/(tag+'.json')).write_text(json.dumps(dict(labels=list(labels),confusion=cm.tolist(),recall=recall.tolist(),f1=f.tolist(),calibration=cal)))
    return stats
def grid(file,examples,size=112):
    canvas=Image.new('RGB',(size*len(examples[0]),(size+18)*len(examples)),'white')
    draw=ImageDraw.Draw(canvas)
    for i,row in enumerate(examples):
        for j,(pix,label) in enumerate(row):
            x=j*size;y=i*(size+18)
            canvas.paste(Image.fromarray(pix).resize((size,size)),(x,y+18))
            draw.text((x,y),str(label),fill='black')
    canvas.save(file)
