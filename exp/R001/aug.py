"""E3 training-only envelope, validation perturbations and region ordering."""
from common import *
from views import jitter,TF
from scipy.spatial.distance import mahalanobis
from sklearn.decomposition import PCA

def balanced(ds,s,tag):
    rng=np.random.default_rng(811)
    groups=defaultdict(list)
    for d in ds:
        for i in fiveids(d,s):groups[d,meta(d)[i][tag]].append(i)
    n=min(map(len,groups.values()))
    return {d:np.concatenate([rng.choice(g,n,replace=False) for (dom,k),g in sorted(groups.items()) if dom==d]) for d in ds}
def draw_aug(x,idx,view,ws):
    if view=='clean':return x
    if view=='jitter':return jitter(x,idx,1.)
    if view=='hema':return jitter(x,idx,1.,(.3,.2,.3,.15))
    if view=='solar':return torch.where(x>=128,255-x,x)
    if view=='gray':return TF.rgb_to_grayscale(x.permute(0,3,1,2),3).permute(0,2,3,1)
    _,h=fit(x)
    rng=np.random.default_rng(int(idx[0])+991)
    w=ws[rng.integers(len(ws),size=(len(x),2))]
    alpha=rng.random((len(x),1,1))
    target=unit(torch.as_tensor(w[:,0]*alpha+w[:,1]*(1-alpha),device='cuda',dtype=torch.float32))
    return synth(target,h,x.shape[1])
def distance(x):
    mu=x.mean(0)
    inv=np.linalg.pinv(np.cov(x.T))
    def rad(v):return np.sqrt(np.maximum(0,((v-mu)@inv*(v-mu)).sum(1)))
    return rad,np.quantile(rad(x),.99)
def regions(x,masks):
    res=[]
    for img,m in zip(x.cpu().numpy(),masks):
        row=[]
        for flag in [m==2,(m==1)|(m==5),m==4]:
            if flag.any():
                c=img[flag].mean(0).astype('float32')[None,None,:]/255
                h,s,v=cv2.cvtColor(c,cv2.COLOR_RGB2HSV)[0,0]
                l=cv2.cvtColor(c,cv2.COLOR_RGB2LAB)[0,0,0]
                row.append([l,h if s>.0001 else np.nan]+list(c[0,0]*255))
            else:row.append([np.nan]*5)
        res.append(row)
    return np.array(res)
def audit():
    torch.cuda.set_device(1)
    train=balanced(six,'train','five')
    ws=[];labs=[];hold={};man={}
    for d in six:
        idx=train[d]
        val=fiveids(d,'val')
        if not len(val):
            parents={meta(d)[i]['parent'] for i in idx}
            pool=[i for i in fiveids(d,'train') if meta(d)[i]['parent'] not in parents]
            val=np.random.default_rng(883).choice(pool,len(idx),replace=False)
        hold[d]=val;man[d]=dict(train=idx.tolist(),validation=val.tolist())
        for b in batches(idx,64):
            x=get(d,b)
            labs.append(labstats(x));ws.append(fit(x)[0].cpu().numpy())
        print('train',d,len(idx),'validation',len(val))
    (out/'sample.json').write_text(json.dumps(man))
    ws=np.concatenate(ws);labs=np.concatenate(labs)
    rad,limit=distance(labs);od,odlim=distance(ws.reshape(-1,9))
    pca=PCA(2).fit(labs)
    print('limits',limit,odlim)
    np.savez(out/'boundary.npz',lab=labs,W=ws,threshold=limit,od_threshold=odlim,pc=pca.transform(labs))
    views=['clean','jitter','hema','solar','gray','mix']
    allrows=[];reg=[];summary=[]
    for d in six+['WB']:
        idx=hold[d] if d!='WB' else ids('WB','val')
        if d=='WB':masks=np.load(rgb/'WB_mask.npy',mmap_mode='r')
        imgs16=defaultdict(list)
        for b in batches(idx,24 if d=='WB' else 96):
            x=get(d,b)
            for v in views:
                y=draw_aug(x,b,v,ws)
                if d=='WB':
                    z=regions(y,masks[b])
                    if v=='clean':orig=z
                    for i,k in enumerate(b):
                        rec=dict(view=v,dataset=d,id=meta(d)[k]['id'])
                        for a,n in enumerate(['nucleus','cytoplasm','rbc']):
                            for h,t in enumerate(['L','Hue','R','G','B']):rec[n+'_'+t]=z[i,a,h]
                        for a,c in [(0,1),(0,2),(1,2)]:
                            for j,t in enumerate(['L','Hue']):
                                old=orig[i,a,j]-orig[i,c,j];new=z[i,a,j]-z[i,c,j]
                                rec[f'flip_{a}{c}_{t}']=float(old*new<0) if np.isfinite(old*new) and old and new else np.nan
                        reg.append(rec)
                        if len(imgs16[v])<16:
                            imgs16[v].append((y[i].cpu().numpy(),v+' '+str(k)))
                else:
                    l=labstats(y);z=fit(y)[0].cpu().numpy()
                    a=rad(l);c=od(z.reshape(-1,9));pc=pca.transform(l)
                    for i,k in enumerate(b):
                        allrows.append(dict(dataset=d,id=meta(d)[k]['id'],view=v,lab=a[i],od=c[i],outside_lab=int(a[i]>limit),outside_od=int(c[i]>odlim),pc1=pc[i,0],pc2=pc[i,1]))
        if d=='WB':grid(out/'regions.png',list(zip(*[imgs16[v] for v in views])),156)
        print('audit',d,len(idx))
    table(out/'color_samples.csv',allrows);table(out/'region_samples.csv',reg)
    for d in six+['pooled']:
        for v in views:
            rows=[r for r in allrows if r['view']==v and (d=='pooled' or d==r['dataset'])]
            summary.append(dict(dataset=d,view=v,n=len(rows),outside_lab=np.mean([r['outside_lab'] for r in rows]),outside_od=np.mean([r['outside_od'] for r in rows])))
    table(out/'color.csv',summary)
    s=[]
    for v in views:
        for k in reg[0]:
            if k.startswith('flip'):
                value=[r[k] for r in reg if r['view']==v and np.isfinite(r[k])]
                s.append(dict(view=v,contrast=k,valid=len(value),flip=np.mean(value) if value else np.nan))
    table(out/'regions.csv',s)
if __name__=='__main__':audit()
