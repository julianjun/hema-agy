"""Fixed frozen classification probes. Only the source fit sees source labels."""
from design import *
from sklearn.metrics import f1_score
import torch
from torch.nn import functional as F
import time
from concurrent.futures import ThreadPoolExecutor
def features(base,d):
    blocks=sorted(base.glob(f'{d}.*.npy'))
    x=np.concatenate([np.load(p,mmap_mode='r') for p in blocks])
    assert len(x)==len(meta(d)),(d,len(x))
    return torch.from_numpy(x).cuda()
def linear(x,y,k,c=1.,prior=None):
    # Sum cross entropy plus L2 / (2C). Intercept unpenalized.
    x=F.normalize(x)
    y=torch.as_tensor(y,device=x.device,dtype=torch.long)
    w=x.new_zeros(k,x.shape[1],requires_grad=True)
    b=x.new_zeros(k,requires_grad=True)
    opt=torch.optim.LBFGS([w,b],lr=1,max_iter=200,history_size=10,tolerance_change=1e-7,line_search_fn='strong_wolfe')
    def loss():
        opt.zero_grad(set_to_none=True)
        penalty=w if prior is None else w-prior[0]
        obj=F.cross_entropy(F.linear(x,w,b),y,reduction='sum')+penalty.square().sum()/(2*c)
        obj.backward()
        return obj
    opt.step(loss)
    assert w.isfinite().all() and b.isfinite().all()
    return w.detach(),b.detach()
def proto(x,y,k):
    x=F.normalize(x)
    w=x.new_zeros(k,x.shape[1])
    w.index_add_(0,torch.as_tensor(y,device=x.device,dtype=torch.long),x)
    return F.normalize(w),None
def logits(x,h):
    w,b=h
    return F.linear(F.normalize(x),w,b)*(10 if b is None else 1)
def valc(x,y,a,b,k):
    def score(c):
        p=logits(x[b],linear(x[a],y[a],k,c)).argmax(1).cpu().numpy()
        return f1_score(y[b],p,labels=np.arange(k),average='macro',zero_division=0)
    scores={c:score(c) for c in (.1,1.,10.)}
    return max(scores,key=scores.get),scores
def predictions(z,y):
    y=torch.as_tensor(y,dtype=torch.long,device=z.device)
    conf,p=z.softmax(-1).max(1)
    loss=F.cross_entropy(z,y,reduction='none')
    true=z.gather(1,y[:,None]).flatten()
    alt=z.scatter(1,y[:,None],-torch.inf).max(1).values
    return np.stack([p.cpu().numpy(),conf.cpu().numpy(),loss.cpu().numpy(),(true-alt).cpu().numpy()])
def cm_score(y,p,k):
    a=np.bincount(y*k+p,minlength=k*k).reshape(k,k)
    recall=a.diagonal()/a.sum(1).clip(1)
    f1=2*a.diagonal()/(a.sum(0)+a.sum(1)).clip(1)
    return a,recall,f1
def encode_y(t,df,names):
    code={s:i for i,s in enumerate(names)}
    return np.array([code.get(label(t,s),-1) for s in df.label],int)
def save_csv(df,p):
    df.to_csv(p,index=False,float_format='%.7g',compression={'method':'gzip','compresslevel':2})
def classify(base,dest,tasks=None):
    torch.cuda.set_per_process_memory_fraction(.56)
    torch.set_num_threads(1)
    design=json.loads(next(R.glob('E1/*freeze*/classification.json')).read_text())
    dest.mkdir(exist_ok=True,parents=True)
    pool=ThreadPoolExecutor(2)
    jobs=[];summary=[];details=[];tuning={}
    @lru_cache(2)
    def get(d):return features(base,d)
    for t in tasks or design:
        tic=time.monotonic()
        cfg=design[t]
        src,tgt,labels=cfg['src'],cfg['tgt'],cfg['classes']
        k=len(labels)
        a,b=meta(src),meta(tgt)
        tr,_=subset(t,src,a,'source' if t=='C12' else 'train')
        te,_=subset(t,tgt,b,'test')
        x=get(src);v=get(tgt)
        y=encode_y(t,a,labels);u=encode_y(t,b,labels)
        assert y[tr].min()>=0 and u[te].min()>=0
        query=v[te]
        folder=dest/t
        folder.mkdir(exist_ok=True)
        def emit(method,heads,c=1.):
            for h,clf in heads.items():
                z=logits(query,clf)
                p,conf,loss,margin=predictions(z,u[te])
                cm,rec,f1=cm_score(u[te],p.astype(int),k)
                row=dict(task=t,mode=method,head=h,n=len(te),k=k,c=c,macro=f1.mean(),ba=rec.mean())
                for tier in ('Head','Medium','Tail'):
                    ix=[i for i,l in enumerate(labels) if cfg['tier'][l]==tier]
                    row[tier]=rec[ix].mean()
                summary.append(row)
                for i,l in enumerate(labels):
                    details.append(dict(task=t,mode=method,head=h,label=l,tier=cfg['tier'][l],count=cm[i].sum(),recall=rec[i],f1=f1[i],cm=cm[i].tolist()))
                df=b.iloc[te][[q for q in ['id','group','patient','area','edge','offset','label'] if q in b]].copy()
                df=df.assign(dataset=tgt,ix=te,y=u[te],pred=p.astype(int),confidence=conf,loss=loss,margin=margin)
                jobs.append(pool.submit(save_csv,df,folder/f'{method}_{h}.csv.gz'))
        cross=t in CROSS
        c=1.
        if not cross and t!='Ace8':
            c,tuning[t]=valc(x,y,*cfg['inner'],k)
        heads=dict(linear=linear(x[tr],y[tr],k,c),proto=proto(x[tr],y[tr],k))
        emit('zero' if cross else 'full',heads,c)
        torch.save(heads,folder/'heads.pt')
        if 'supports' in cfg:
            if cross:
                target,_=subset(t,tgt,b,'train')
                c=1.
                if tgt!='Ace8':c,tuning[t]=valc(v,u,*cfg['inner'],k)
                emit('matched',dict(linear=linear(v[target],u[target],k,c),proto=proto(v[target],u[target],k)),c)
            for seed,groups in cfg['supports'].items():
                for n in (5,20):
                    ix=np.concatenate([p[:n] for p in groups])
                    xk,yk=v[ix],u[ix]
                    h=dict(linear=linear(xk,yk,k),proto=proto(xk,yk,k))
                    emit(f'target{n}_{seed}',h)
                    if cross:
                        w=F.normalize((h['proto'][0]+heads['proto'][0])*.5)
                        emit(f'adapt{n}_{seed}',dict(linear=linear(xk,yk,k,prior=heads['linear']),proto=(w,None)))
        print('probe',t,len(te),time.monotonic()-tic)
        del x,v,query
    pool.shutdown()
    for f in jobs:f.result()
    pd.DataFrame(summary).to_csv(dest/'summary.csv',index=False)
    pd.DataFrame(details).to_csv(dest/'classes.csv',index=False)
    (dest/'tuning.json').write_text(json.dumps(tuning))
    (dest/'complete').touch()
if __name__=='__main__':classify(Path(sys.argv[1]),out)
