from pathlib import Path
import os,sys,torch,json
import numpy as np,pandas as pd
from hema_pretrain.od import restain,fit_bases
from concurrent.futures import ProcessPoolExecutor
out=Path(os.environ['LAB_RUN_DIR'])
def limit(gib=12.5):
    torch.cuda.set_per_process_memory_fraction(gib*2**30/torch.cuda.get_device_properties(0).total_memory)
def fit(x):
    v=x.flatten(1,2)
    keep=(-(v.float()/255).clamp_min(1/255).log()).square().sum(-1)>.15**2
    idx=torch.rand(keep.shape,device='cuda').masked_fill_(~keep,-1).topk(4096,sorted=True).indices
    return fit_bases(v.gather(1,idx[:,:,None].expand(-1,-1,3)),keep.sum(1).clamp_max(4096))
def worker(job):
    gpu,ix,pool=job
    os.environ['CUDA_VISIBLE_DEVICES']=str(gpu)
    limit()
    torch.manual_seed(310+gpu)
    a=np.load(pool/'images.npy','r')
    ret=[]
    for j in range(0,len(ix),128):
        x=torch.as_tensor(a[ix[j:j+128]],device='cuda')
        assert (x.flatten(1).amax(1)>0).all()
        w,ok=fit(x)
        ret.append((w.cpu().numpy(),ok.cpu().numpy()))
        if j%4096==0:print(gpu,j)
    return np.concatenate([w for w,v in ret]),np.concatenate([v for w,v in ret])
class Bank:
    def __init__(self,base):
        a=np.load(base/'stain.npz')
        self.w=torch.as_tensor(a['w'],device='cuda')
        self.valid=a['ok']
        self.src=a['src']
        self.names=a['names']
        self.bank=[np.flatnonzero((self.src==i)&self.valid) for i in range(len(self.names))]
        assert all(len(b) for b in self.bank)
        self.count=np.zeros(len(self.names),int)
    def mix(self,x,ix,rng,wb=False):
        n=len(x)
        if wb:
            w,ok=fit((x.permute(0,2,3,1)*255).round().byte())
            valid=ok.cpu().numpy()
            dom=rng.integers(len(self.bank),size=n)
        else:
            w=self.w[ix]
            valid=self.valid[ix]
            dom=(self.src[ix]+rng.integers(1,len(self.bank),size=n))%len(self.bank)
        use=valid & (rng.random(n)<.8)
        donor=np.empty(n,int)
        for i,b in enumerate(self.bank):
            sel=dom==i
            donor[sel]=rng.choice(b,sel.sum())
            self.count[i]+=(sel&use).sum()
        alpha=x.new_tensor(rng.uniform(.2,1,n))
        scale=x.new_tensor(rng.uniform(-.15,.15,(n,2))).exp()
        y=restain(x,w,self.w[donor],alpha,scale)
        return torch.where(torch.as_tensor(use,device='cuda')[:,None,None,None],y,x),use,donor
def audit(pool):
    from aug import labstats,regions,grid,distance,get,ids,source,batches
    rng=np.random.default_rng(888)
    torch.manual_seed(888)
    bank=Bank(out)
    a=np.load(pool/'images.npy','r')
    def rgb(y):return (y.permute(0,2,3,1)*255).round().byte()
    stats=[];aug=[];pairs=[];info=[]
    for ix in batches(rng.choice(len(a),2000,replace=False),64):
        x=torch.as_tensor(a[ix],device='cuda')
        z,use,donor=bank.mix(x.permute(0,3,1,2)/255,ix,rng)
        y=rgb(z)
        stats.append(labstats(x));aug.append(labstats(y))
        for i,k in enumerate(ix):
            info.append((k,donor[i],use[i]))
            if len(pairs)<24 and use[i]:
                pairs.append([(x[i].cpu().numpy(),str(k)),(y[i].cpu().numpy(),str(donor[i]))])
    grid(out/'pairs.png',[sum(pairs[i:i+4],[]) for i in range(0,24,4)],142)
    reference=np.concatenate([labstats(torch.as_tensor(a[ix],device='cuda')) for ix in batches(rng.choice(len(a),4000,replace=False),64)])
    rad,thr=distance(reference)
    df=pd.DataFrame(info,columns=['index','donor','applied'])
    df['original']=rad(np.concatenate(stats));df['mixed']=rad(np.concatenate(aug));df['threshold']=thr
    df.to_csv(out/'lab.csv',index=False)
    print('lab outside', (df.mixed>thr).mean())
    masks=np.load(source('WB')/'WB_mask.npy','r')
    data=[]
    for ix in batches(ids('WB','val'),16):
        x=get('WB',ix)
        z,use,donor=bank.mix(x.permute(0,3,1,2)/255,ix,rng,True)
        old,new=[regions(v,masks[ix]) for v in (x,rgb(z))]
        for i,k in enumerate(ix):
            row=dict(index=k,applied=use[i],donor=donor[i])
            for j,s in enumerate(['L','Hue']):
                p,q=[v[i,0,j]-v[i,1,j] for v in (old,new)]
                row[s]=float(p*q<0) if p*q and np.isfinite(p*q) else np.nan
            data.append(row)
    df=pd.DataFrame(data)
    assert len(df)==1028
    df.to_csv(out/'wb.csv',index=False)
    print(df[['L','Hue']].agg(['count','mean']))
if __name__=='__main__':
    pool=Path(sys.argv[1])
    assert (pool/'ready').exists()
    df=pd.read_parquet(pool/'train_pool_100k.parquet')
    src,names=pd.factorize(df.source)
    with ProcessPoolExecutor(4) as pp:
        result=list(pp.map(worker,[(i,ix,pool) for i,ix in enumerate(np.array_split(np.arange(len(df)),4))]))
    w,ok=[np.concatenate(x) for x in zip(*result)]
    np.savez(out/'stain.npz',w=w,ok=ok,src=src,names=np.asarray(names,dtype=str))
    df[~ok].to_csv(out/'failures.csv',index=False)
    print('fit',ok.sum(),len(ok))
    limit()
    audit(pool)
    (out/'ready').touch()
