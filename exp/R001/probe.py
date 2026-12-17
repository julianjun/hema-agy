import numpy as np
import torch,json
from torch import nn
from torch.nn import functional as F
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from itertools import product
from pathlib import Path

def partition(meta,tag='label',subset=None):
    t=np.array([r[tag] for r in meta])
    keep=np.ones(len(t),bool) if subset is None else np.asarray(subset)
    labels=sorted(set(t[keep]))
    y=np.array([labels.index(v) if v in labels else -1 for v in t])
    s=np.array([r['split'] for r in meta])
    tr,va,te=[np.where(keep&(s==side))[0] for side in ('train','val','test')]
    if not len(va):
        # Reserve parent groups inside train. Never tune on the external holdout.
        rng=np.random.default_rng(43)
        groups=sorted({meta[i]['parent'] for i in tr})
        dev=set(rng.choice(groups,max(1,round(.12*len(groups))),replace=False))
        va=np.array([i for i in tr if meta[i]['parent'] in dev],int)
        tr=np.setdiff1d(tr,va)
    return labels,y,tr,va,te

def linear(x,y,tr,va,path):
    curve=[]
    best=None
    for c in [.001,.01,.1,1.,10.]:
        fit=LogisticRegression(C=c,max_iter=1000,solver='lbfgs',tol=1.e-5).fit(x[tr],y[tr])
        score=lambda ids:float(f1_score(y[ids],fit.predict(x[ids]),average='macro',zero_division=0))
        val=score(va)
        curve.append(dict(C=c,train=score(tr),val=val,n_iter=int(fit.n_iter_.max())))
        if best is None or val>best[0]:best=(val,c)
    Path(path).write_text(json.dumps(dict(selected=best[1],sweep=curve)))
    return LogisticRegression(C=best[1],max_iter=1000,solver='lbfgs',tol=1.e-5).fit(x[tr],y[tr])

def confusion(y,p,k):
    return torch.bincount((y.long()*k+p.long()).flatten(),minlength=k*k).reshape(k,k)
def metrics(m):
    tp=m.diagonal(dim1=-2,dim2=-1)
    den=m.sum(-1)+m.sum(-2)
    def ratio(a,b):
        return torch.where(b>0,a/b,torch.nan)
    return ratio(tp,den-tp),ratio(2*tp,den)

def dense_fit(x,y,tr,va,k,path,epochs=10,params=None):
    # Source features and full resolution masks. Six separate AdamW states.
    device=x.device
    params=params or list(product([1e-4,3e-4,1e-3],[1e-4,1e-3]))
    best=-1;curve=[]
    for lr,wd in params:
        torch.manual_seed(34)
        net=nn.Sequential(nn.BatchNorm2d(x.shape[1]),nn.Conv2d(x.shape[1],k,1)).to(device)
        opt=torch.optim.AdamW(net.parameters(),lr=lr,weight_decay=wd)
        gen=np.random.default_rng(73)
        for epoch in range(epochs):
            net.train();losses=[]
            for ids in torch.tensor(gen.permutation(tr),device=device).split(32):
                z=net(x[ids].float())
                loss=F.cross_entropy(F.interpolate(z,y.shape[-2:],mode='bilinear'),y[ids].long())
                opt.zero_grad(set_to_none=True);loss.backward();opt.step()
                losses.append(loss.detach())
            net.eval()
            with torch.no_grad():
                m=torch.zeros(k,k,device=device,dtype=torch.long)
                for ids in (torch.as_tensor(va,device=device).split(32) if len(va) else []):
                    z=net(x[ids].float())
                    pred=F.interpolate(z,y.shape[-2:],mode='bilinear').argmax(1)
                    m+=confusion(y[ids],pred,k)
                score=metrics(m)[0].nanmean().item() if len(va) else 0
            curve.append([lr,wd,epoch,torch.stack(losses).mean().item(),score])
        if score>best:best,chosen,pair=score,net,(lr,wd)
    Path(path).write_text(json.dumps(dict(selected=pair,columns=['lr','wd','epoch','loss','val_mIoU'],curve=curve)))
    return chosen
