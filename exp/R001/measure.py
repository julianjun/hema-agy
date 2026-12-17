"""E2 paired evaluation, without fitting anything on shifted images."""
import os,sys,json,csv,gzip,random,time
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import cv2
import numpy as np
import torch
from torch.nn import functional as F
from probe import partition,linear,dense_fit,metrics
from encoder import build,encode,side
from views import apply,views,targets,paired_lab,rgb,out
from sklearn.metrics import confusion_matrix
from PIL import Image, ImageDraw
cv2.setNumThreads(1)
sn=next(Path('runs/R001/E2').glob('*-snmf'))

def batches(ids,b):
    for i in range(0,len(ids),b):yield ids[i:i+b]

def change_size(x,n):
    if x.shape[1]==n:return x
    return F.interpolate(x.permute(0,3,1,2).float(),(n,n),mode='bicubic').round().clamp(0,255).byte().permute(0,2,3,1)

def extract(net,img,ids,n,dense):
    for i in batches(ids,24 if dense else 192):
        x=torch.as_tensor(img[i],device='cuda')
        yield encode(net,change_size(x,n),dense)

def features(net,img,ids,n,dense):
    offset=0
    for a in extract(net,img,ids,n,dense):
        if not offset:z=torch.empty((len(ids),*a.shape[1:]),device='cuda',dtype=a.dtype)
        z[offset:offset+len(a)]=a
        offset+=len(a)
    assert offset==len(ids)
    return z

def masks(d,ids,n):
    a=np.load(rgb/f'{d}_mask.npy',mmap_mode='r')
    y=torch.empty((len(ids),n,n),device='cuda',dtype=torch.uint8)
    lut=torch.tensor([0,1,2,0,0,1],device='cuda',dtype=torch.uint8)
    for idx in batches(np.arange(len(ids)),64):
        v=torch.as_tensor(a[ids[idx]],device='cuda')
        if d=='WB':v=lut[v.long()]
        if n!=v.shape[-1]:v=F.interpolate(v[:,None],(n,n),mode='nearest')[:,0]
        y[idx]=v
    return y

def table(path,rows):
    if not len(rows):return
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)

def main(gpu,name,d,mini=False):
    start=time.time()
    torch.cuda.set_device(gpu)
    torch.set_num_threads(1)
    torch.backends.cudnn.allow_tf32=True
    net=build(name)
    path=out/f'{name}_{d}'
    path.mkdir(exist_ok=True)
    dense=d in ['WB','RG']
    n=side(name) if dense else 224
    meta=json.loads((rgb/(d+'.json')).read_text())
    img=np.load(rgb/(d+'.npy'),mmap_mode='r')
    dec=np.load(sn/(d+'_stain.npz'))
    assert np.array_equal(dec['ids'],np.arange(len(meta)))
    weights=torch.as_tensor(dec['W'],device='cuda')
    conc=np.load(sn/(d+'_H.npy'),mmap_mode='r')
    templates={a:torch.as_tensor(np.load(sn/f'{a}_stain.npz')['template'],device='cuda') for a in targets}
    report=[];groups=[];calibration=[];confusions=[]
    # In a smoke test use train/validation only, including the mock query.
    def split(tag,keep):
        names,y,tr,va,te=partition(meta,tag,keep)
        if mini:
            def sample(indices,n):
                return np.concatenate([indices[y[indices]==j][:n] for j in np.unique(y[indices])])
            tr=sample(tr,8)
            fake,va=va[::2],va[1::2]
            va=sample(va,4)
            te=sample(fake,2)
        return names,y,tr,va,te
    configs={}
    if dense:
        _,_,tr,va,te=split('label',None)
        ids=np.r_[tr,va]
        print(name,d,'fit patches',len(ids),time.time()-start)
        feats=features(net,img,ids,n,True)
        y=masks(d,ids,n)
        head=dense_fit(feats,y,np.arange(len(tr)),np.arange(len(tr),len(ids)),3,path/'head.json',epochs=1 if mini else 10)
        if d=='RG' and not mini:
            best=json.loads((path/'head.json').read_text())['selected']
            head=dense_fit(feats,y,np.arange(len(ids)),np.array([],int),3,path/'refit.json',params=[best])
        del feats,y
        torch.cuda.empty_cache()
        truth=masks(d,te,n)
        configs['seg']=(['background','cytoplasm','nucleus'],None,np.arange(len(te)),head)
        trained=tr
    else:
        training=np.array([i for i,r in enumerate(meta) if r['split']!='test'])
        data={}
        for tag in (['label','five'] if d=='KU' else ['five']):
            data[tag]=split(tag,[bool(r[tag]) for r in meta])
        if mini:training=np.unique(np.concatenate([np.r_[tr,va] for _,_,tr,va,t in data.values()]))
        z=features(net,img,training,n,False).cpu().numpy()
        x=np.zeros((len(meta),z.shape[1]),np.float32);x[training]=z
        te=np.unique(np.concatenate([a[4] for a in data.values()]))
        for tag,(labels,y,tr,va,t) in data.items():
            print(name,d,tag,'linear',len(tr),len(va),len(t),time.time()-start)
            fit=linear(x,y,tr,va,path/(tag+'.json'))
            assert set(fit.classes_)==set(range(len(labels)))
            configs[tag]=(labels,y[t],np.searchsorted(te,t),fit)
        trained=training
    assert not set(trained)&set(te)
    (path/'split.json').write_text(json.dumps(dict(fit_pool=trained.tolist(),query=te.tolist())))
    print(name,d,'scoring',len(te),time.time()-start)
    # Query aligned caches avoid random NFS reads over the entire sweep.
    test_h=conc[te]
    test_x=img[te]
    test_w=weights[te]
    base={};diag={}
    def transform(index,v):
        raw=torch.as_tensor(test_x[index],device='cuda')
        hh=None if v in ['gray','solar','clean'] or v.startswith('jitter') else torch.as_tensor(test_h[index],device='cuda').float()
        return apply(raw,te[index],v,test_w[index],hh,templates)
    with gzip.open(path/'per_sample.csv.gz','wt',compresslevel=2,newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['id','task','view','true','pred','confidence','loss','w2','mae','flip','cosine_drift','foreground','dice','nucleus','cytoplasm'])
        for view in (['clean','recon','D1_1.0','jitter_1.0','solar'] if mini else views):
            parts=defaultdict(list)
            for j in batches(np.arange(len(te)),24 if dense else 160):
                aug=transform(j,view)
                cpu=aug.cpu().numpy()
                # E2 W2 is computed once per sample and condition by the designated model.
                if name=='BloomS' or mini:
                    parts['w2'].append(np.array([paired_lab(a,b) for a,b in zip(test_x[j],cpu)]))
                parts['mae'].append(np.abs(test_x[j].astype('float32')-cpu).mean(axis=(1,2,3)))
                z=encode(net,change_size(aug,n),dense)
                if dense:
                    with torch.no_grad():
                        logit=F.interpolate(head(z.float()),(n,n),mode='bilinear')
                        y=truth[j].long()
                        p=logit.argmax(1)
                        code=(y*3+p).flatten(1)
                        cm=torch.zeros((len(j),9),device=y.device,dtype=torch.long)
                        cm.scatter_add_(1,code,torch.ones_like(code))
                        cm=cm.view(-1,3,3)
                        if view=='clean':
                            if 'mask' not in base:base['mask']=torch.empty_like(truth)
                            base['mask'][j]=p.byte()
                        parts['flip'].append((base['mask'][j]!=p).float().mean((1,2)).cpu().numpy())
                        parts['cm'].append(cm.cpu().numpy())
                        parts['loss'].append(F.cross_entropy(logit,y,reduction='none').mean((1,2)).cpu().numpy())
                        parts['conf'].append(logit.softmax(1).amax(1).mean((1,2)).cpu().numpy())
                        z=z.float().mean((2,3))
                parts['features'].append(z.cpu().numpy())
            a={key:np.concatenate(value) for key,value in parts.items()}
            z=a['features']
            if view=='clean':base['z']=z
            drift=np.zeros(len(z)) if view=='clean' else np.maximum(0,1-F.cosine_similarity(torch.from_numpy(z),torch.from_numpy(base['z'])).numpy())
            for tag,(labels,y,j,probe) in configs.items():
                row=dict(model=name,dataset=d,task=tag,view=view,n=len(j),
                         mae=a['mae'][j].mean(),cosine_drift=drift[j].mean(),
                         mean_shift=np.linalg.norm(z[j].mean(0)-base['z'][j].mean(0)))
                if 'w2' in a:row['w2']=a['w2'][j].mean()
                if dense:
                    m=torch.from_numpy(a['cm'])
                    iou,dice=metrics(m.sum(0))
                    per=metrics(m)[1].numpy()
                    fg=(a['cm'][:,1:].sum((1,2))/(n*n))
                    row.update(miou=iou.nanmean().item(),dice=dice.nanmean().item())
                    for k,label in enumerate(labels):
                        row['dice_'+label]=dice[k].item()
                        row['iou_'+label]=iou[k].item()
                        groups.append(dict(view=view,label=label,n=int(m[:,k,:].sum()),dice=dice[k].item(),iou=iou[k].item()))
                    flip=a['flip'];loss=a['loss'];confidence=a['conf']
                    true=pred=['']*len(j)
                    extra=np.column_stack((fg,np.nanmean(per[:,1:],1),per[:,2],per[:,1]))
                else:
                    prob=probe.predict_proba(z[j])
                    pred=prob.argmax(1);confidence=prob.max(1)
                    if view=='clean':base[tag]=pred
                    flip=(pred!=base[tag]).astype(float)
                    true=y
                    loss=-np.log(np.maximum(prob[np.arange(len(y)),y],1.e-30))
                    cm=confusion_matrix(y,pred,labels=np.arange(len(labels)))
                    f1=metrics(torch.from_numpy(cm))[1].numpy()
                    row.update(macro_f1=np.nanmean(f1),accuracy=np.mean(pred==y))
                    for k,label in enumerate(labels):
                        idx=true==k
                        groups.append(dict(task=tag,view=view,label=label,n=int(idx.sum()),f1=f1[k],recall=np.mean(pred[idx]==k) if idx.any() else np.nan,flip=flip[idx].mean() if idx.any() else np.nan))
                        for h,t in enumerate(labels):confusions.append(dict(task=tag,view=view,true=label,pred=t,count=cm[k,h]))
                    ece=0
                    for k in range(15):
                        idx=np.minimum((confidence*15).astype(int),14)==k
                        if idx.any():
                            acc=(pred[idx]==y[idx]).mean();c=confidence[idx].mean()
                            calibration.append(dict(task=tag,view=view,bin=k,n=int(idx.sum()),accuracy=acc,confidence=c))
                            ece+=idx.mean()*abs(acc-c)
                    row['ece']=ece
                    extra=[['']*4]*len(j)
                row['flip']=flip.mean()
                report.append(row)
                for b,ii in enumerate(j):
                    writer.writerow([meta[te[ii]]['id'],tag,view,true[b],pred[b],confidence[b],loss[b],a['w2'][ii] if 'w2' in a else '',a['mae'][ii],flip[b],drift[ii],*extra[b]])
                if tag==next(iter(configs)):
                    diag[view]=(loss.copy(),np.array(true),np.array(pred))
            if view in ('recon','clean') or view.endswith('_1.0') or view=='solar':
                print(name,d,view,report[-1],round(time.time()-start,1))
            table(path/'scores.csv',report)
    table(path/'groups.csv',groups);table(path/'calibration.csv',calibration);table(path/'confusion.csv',confusions)
    montage(path,diag,transform,te,meta,dense,net,head if dense else None,truth if dense else None,n)
    (path/'done').touch()
    print('finished',name,d,round(time.time()-start))

@torch.no_grad()
def montage(path,diag,transform,te,meta,dense,net,head,truth,n):
    vlist=['clean','recon']+[v for v in diag if v.startswith('D1_')]
    compare=[v for v in diag if v!='clean']
    losses=np.stack([diag[v][0] for v in compare])
    worst=losses.argmax(0)
    rank=(losses.max(0)-diag['clean'][0]).argsort()
    palette=np.array([[15,18,25],[242,172,50],[89,127,230]],np.uint8)
    for mode,idx in [('best',rank[:16]),('worst',rank[-16:][::-1])]:
        step=146 if not dense else 274
        canvas=Image.new('RGB',(128*(len(vlist)+1),step*len(idx)),'white')
        draw=ImageDraw.Draw(canvas)
        for j,i in enumerate(idx):
            chosen=vlist+[compare[worst[i]]]
            pixels=torch.cat([transform(np.array([i]),v) for v in chosen])
            if dense:
                p=head(encode(net,change_size(pixels,n),True).float())
                m=F.interpolate(p,(n,n),mode='bilinear').argmax(1).cpu().numpy()
            for col,(v,x) in enumerate(zip(chosen,pixels.cpu().numpy())):
                px,py=128*col,step*j
                text=v
                if col==0:text=str(meta[te[i]]['id'])
                if dense:
                    mask=truth[i].cpu().numpy() if col==0 else m[col]
                    canvas.paste(Image.fromarray(palette[mask]).resize((128,128),0),(px,py+146))
                else:text+=f' {diag[v][1][i]}>{diag[v][2][i]}'
                canvas.paste(Image.fromarray(x).resize((128,128)),(px,py+18))
                draw.text((px,py),text,fill='black')
        canvas.save(path/(mode+'.png'))
def worker(spec):
    gpu,tasks,mini=spec
    failures=[]
    for name,d in tasks:
        try:
            main(gpu,name,d,mini)
        except Exception:
            import traceback
            traceback.print_exc()
            failures.append((name,d))
        torch.cuda.empty_cache()
    if failures:raise RuntimeError(failures)
if __name__=='__main__':
    smoke='--smoke' in sys.argv
    if smoke:
        jobs=[[('BloomS','KU')],[('BloomB','WB')],[('RedDino','RG')],[('DINOv3','Ace')]]
    else:
        # Fixed assignment, all task pairs unique.
        jobs=[[('BloomB',d) for d in ['RG','Ace','WB','KU']],
              [('BloomS',d) for d in ['Ace','RG','KU','WB']],
              [('DINOv2',d) for d in ['KU','WB','RG','Ace']]+[('RedDino',d) for d in ['KU','RG']],
              [('DINOv3',d) for d in ['RG','WB','Ace','KU']]+[('RedDino',d) for d in ['WB','Ace']]]
        assert len(set(sum(jobs,[])))==20
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(worker,[(i,t,smoke) for i,t in enumerate(jobs)]))
