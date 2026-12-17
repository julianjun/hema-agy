"""OD = H @ W, one unit stain vector per row, H >= 0 with L1 penalty."""
import itertools,json,os,sys
from pathlib import Path
import numpy as np
import torch
from torch.nn.functional import normalize
from concurrent.futures import ProcessPoolExecutor
out=Path(os.environ['LAB_RUN_DIR'])
rgb=next(Path('runs/R001/E2').glob('*-rgb'))
def unit(a):return normalize(a,dim=-1)
def ref(x):
    # Direction anchors for blue, eosin pink, azure purple, not measured spectra.
    return unit(x.new_tensor([[1.,.68,.06],[.09,1.,.55],[.63,1.,.16]]))
def fit(x):
    u=-torch.log((x.float()+1)/256).flatten(1,2)
    a=u[:,::max(1,u.shape[1]//2048)].contiguous()
    r=ref(a)
    w=r.expand(len(a),3,3).contiguous()
    h=(a@w.mT)/3
    for i in range(32):
        g=w@w.mT
        p=a@w.mT
        for j in range(2):
            h=h*p/((h@g)+.001)
        v=w*(h.mT@a)/((h.mT@h)@w+1e-7)
        w=unit(torch.where(v.norm(dim=-1,keepdim=True)>1e-5,v,w))
    perms=torch.tensor(list(itertools.permutations(range(3))),device=x.device)
    choices=w[:,perms]
    select=(choices*r).sum((-1,-2)).argmax(1)
    w=choices[torch.arange(len(a)),select]
    return w,solve(u,w)
def solve(u,w):
    # Three-variable nonnegative Lasso. Enumerate supports and retain KKT-feasible optima.
    g=w@w.mT+1.e-6*torch.eye(3,device=w.device)
    p=u@w.mT-.001
    best=torch.zeros_like(p)
    err=torch.zeros_like(p[:,:,:1])
    for k in (1,2,3):
        for idx in itertools.combinations(range(3),k):
            m=w.new_zeros(3);m[list(idx)]=1
            inv=torch.linalg.inv_ex(g*m[None,:]*m[:,None]+torch.diag(1-m))[0]
            h=((p@inv)*m).clamp_min_(0)
            cost=(h*((h@g)-2*p)).sum(-1,keepdim=True)
            best=torch.where(cost<err,h,best)
            err=torch.minimum(err,cost)
    return best
def synth(w,h,n):
    return ((-(h@w)).exp()*256-1).round().clamp_(0,255).byte().view(len(w),n,n,3)
def one(d,src,smoke):
    a=np.load(src/(d+'.npy'),mmap_mode='r')
    meta=json.loads((src/(d+'.json')).read_text())
    ids=np.array([i for i,r in enumerate(meta) if d not in ['D1','AML','Raabin'] or r['split']=='train'])
    if smoke:ids=ids[:4]
    W=[];Q=[];errors=[]
    n=a.shape[1]
    cache=np.lib.format.open_memmap(out/(d+'_H.npy'),mode='w+',dtype='float16',shape=(len(ids),n*n,3))
    batch=32 if n>224 else 128
    for k in range(0,len(ids),batch):
        x=torch.as_tensor(a[ids[k:k+batch]],device='cuda')
        w,h=fit(x)
        assert w.isfinite().all() and (w.norm(dim=2)-1).abs().max()<1e-4
        cache[k:k+len(x)]=h.half().cpu().numpy()
        W.append(w.cpu().numpy());Q.append(torch.quantile(h,.99,dim=1).cpu().numpy())
        z=synth(w,h.half().float(),n)
        errors.extend((z.float()-x).abs().mean((1,2,3)).tolist())
        if k%(batch*50)==0:print(d,k,len(ids),'MAE',np.mean(errors))
    cache.flush()
    W=np.concatenate(W);Q=np.concatenate(Q)
    train=np.array([meta[i]['split']=='train' for i in ids])
    assert train.any()
    template=W[train].mean(0)
    template/=np.linalg.norm(template,axis=1,keepdims=True)
    np.savez(out/(d+'_stain.npz'),W=W,Q=Q,ids=ids,mae=errors,template=template,scale=np.median(Q[train],axis=0))
    print(d,'ready, MAE median,p99:',np.percentile(errors,[50,99]),'train',train.sum())
def worker(args):
    gpu,ds,smoke=args
    torch.cuda.set_device(gpu)
    for d in ds:one(d,rgb,smoke)
if __name__=='__main__':
    jobs=[['WB'],['KU'],['Ace','RG'],['D1','Raabin','AML']]
    with ProcessPoolExecutor(4) as p:list(p.map(worker,[(i,ds,'--smoke' in sys.argv) for i,ds in enumerate(jobs)]))
