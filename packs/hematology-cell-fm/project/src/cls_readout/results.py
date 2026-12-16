"""Paired, whole-group uncertainty for balanced accuracy, reporting only aggregates."""
import csv,json,os,time
from pathlib import Path
import torch
import numpy as np
from sklearn.metrics import roc_auc_score,confusion_matrix
from .model import CFG,ROOT
from .data import read

def savecsv(path,rows):
    if not rows:return
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
def paired(y,preds,groups,stratified=False):
    y=np.asarray(y)
    _,g=np.unique(groups,return_inverse=True)
    ng=g.max()+1
    cls=np.unique(y)
    c=len(cls)
    idx=g*c+np.searchsorted(cls,y)
    def counts(correct):
        return np.bincount(idx,weights=correct,minlength=ng*c).reshape(ng,c)
    arr=np.stack([counts(np.ones(len(y)))]+[counts(p==y) for p in preds],axis=1)
    arr=torch.as_tensor(arr,dtype=torch.float32,device='cuda')
    assert not stratified or ng==len(y)
    sets=[g[y==v] for v in cls] if stratified else [np.arange(ng)]
    actual=arr.sum(0)
    est=(actual[1:]/actual[:1]).mean(1)
    sims=[]
    rng=np.random.default_rng(CFG['seed'])
    n=CFG['bootstrap']
    tries=0
    while n>0 and tries<6*CFG['bootstrap']:
        k=min(128,n)
        samp=np.concatenate([rng.choice(s,size=(k,len(s)),replace=True) for s in sets],axis=1)
        ids=torch.as_tensor(samp,device='cuda')
        w=torch.zeros(k,ng,device='cuda').scatter_add_(1,ids,torch.ones(ids.shape,device='cuda'))
        a=(w@arr.flatten(1)).view(k,-1,c)
        ok=a[:,0].amin(1)>0
        sims.append((a[ok,1:]/a[ok,:1]).mean(2).cpu().numpy())
        n-=len(sims[-1])
        tries+=k
    return est.cpu().numpy(),np.concatenate(sims),tries

def delta(task,name,e,boot):
    lo,hi=np.quantile(boot,[.025,.975]) if len(boot) else (None,None)
    p=min(1.,(1+np.count_nonzero(abs(boot-e)>=abs(e)))/(1+len(boot)))
    return dict(task=task,contrast=name,diff_pp=round(100*float(e),4),
                low_pp=round(100*float(lo),4) if lo is not None else None,
                high_pp=round(100*float(hi),4) if hi is not None else None,
                bootstrap=len(boot),p_centered=p)
class Report:
    def __init__(self,start):
        self.out=Path(os.environ['RH_EXP_DIR'])
        self.private=ROOT/'scratch/t036-run'/os.environ['RH_EXP_ID']
        self.private.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.start=start
        self.tables={x:[] for x in ['scores','contrasts','classes','confusion','checks','errors','fits']}
        self.reps={}
    def log(self,name,**d):
        self.tables['checks'].append(dict(task=name,**d))
    def record(self,name,rs,labels,y,probs,terms,patient=False,examples=True):
        y=np.asarray(y)
        groups=np.asarray([r['group'] for r in rs])
        preds={k:np.argmax(v,1) for k,v in probs.items()}
        assert len(np.unique(y))>=2 and all(len(z)==len(y) for z in preds.values())
        assert all(np.isfinite(v).all() and np.allclose(v.sum(1),1,atol=1.e-4) for v in probs.values())
        pts,bs,tries=paired(y,list(preds.values()),groups,patient)
        self.log(name,groups=len(set(groups)),resamples=len(bs),draws=tries)
        np.savez_compressed(self.private/(name+'.npz'),y=y,groups=groups,**probs)
        for i,(method,p) in enumerate(preds.items()):
            cm=confusion_matrix(y,p,labels=np.arange(len(labels)))
            t=cm.sum(1)
            f=cm.sum(0)
            tp=cm.diagonal()
            q=probs[method]
            conf=q.max(1)
            bins=np.minimum(14,(conf*15).astype(int))
            ece=sum(abs(((p==y)-conf)[bins==j].sum()) for j in range(15))/len(y)
            auc=None
            if patient and (t>0).all():
                auc=roc_auc_score(y,q[:,1]) if len(labels)==2 else roc_auc_score(y,q,multi_class='ovr',average='macro')
            self.tables['scores'].append(dict(task=name,method=method,n=len(y),groups=len(set(groups)),
                balanced_accuracy=round(100*float(pts[i]),5),macro_F1=round(100*float((2*tp/np.maximum(1,t+f))[t>0].mean()),5),
                AUROC=auc,ECE=float(ece),missing_classes=int((t==0).sum())))
            for j,l in enumerate(labels):
                self.tables['classes'].append(dict(task=name,method=method,label=l,n=int(t[j]),
                    recall=100*tp[j]/t[j] if t[j] else None))
                for k in np.nonzero(cm[j])[0]:
                    self.tables['confusion'].append(dict(task=name,method=method,truth=l,pred=labels[k],n=cm[j,k]))
        for term in terms:
            pos,neg=term[:2]
            vec=np.zeros(len(preds))
            for j,m in enumerate(term):vec[list(preds).index(m)]+=(-1 if j in (1,2) else 1)
            v=pts@vec
            b=bs@vec
            title=' - '.join(term[:2])+(' - ('+' - '.join(term[2:])+')' if len(term)==4 else '')
            self.tables['contrasts'].append(delta(name,title,v,b))
            self.reps[name,title]=(v,b)
            if len(term)>2:continue
            counts={}
            for mode,mask in [('gain',(preds[pos]==y)&(preds[neg]!=y)),('loss',(preds[pos]!=y)&(preds[neg]==y)),('both',(preds[pos]==y)&(preds[neg]==y))]:
                counts[mode]=int(mask.sum())
                ids=np.nonzero(mask)[0]
                if examples and not patient and term==terms[0] and len(ids):
                    pick=np.random.default_rng(42).choice(ids,min(len(ids),5),replace=False)
                    for j,k in enumerate(pick):
                        f=self.private/f'{name}-{mode}-{j}-{int(y[k])}.png'
                        read(rs[k]).save(f)
            self.tables['errors'].append(dict(task=name,contrast=title,**counts))
        print('scores',name,len(y),{k:round(100*float(v),2) for k,v in zip(preds,pts)},flush=True)
        self.save()
    def combine(self,name,rows,weights=None):
        weights=np.ones(len(rows))/len(rows) if weights is None else np.array(weights)
        vals=[self.reps[k] for k in rows]
        m=min(len(y) for _,y in vals)
        self.tables['contrasts'].append(delta(name,rows[0][1],sum(w*x for w,(x,_) in zip(weights,vals)),sum(w*y[:m] for w,(_,y) in zip(weights,vals))))
    def save(self):
        by={}
        for r in self.tables['contrasts']:by.setdefault(r['task'],[]).append(r)
        for rows in by.values():
            adj=0
            for i,r in enumerate(sorted(rows,key=lambda r:r['p_centered'])):
                adj=min(1.,max(adj,(len(rows)-i)*r['p_centered']))
                r['p_holm']=adj
        for name,tab in self.tables.items():savecsv(self.out/(name+'.csv'),tab)
    def finish(self):
        self.save()
        d=self.tables['contrasts']
        assert len(d)
        metrics={'overall':{r['task']+' / '+r['contrast']:r['diff_pp'] for r in d},
                 'slices':{r['task']+' / '+r['method']:{'balanced_accuracy':r['balanced_accuracy'],'macro_F1':r['macro_F1']} for r in self.tables['scores']}}
        (self.out/'metrics.json').write_text(json.dumps(metrics,ensure_ascii=False,allow_nan=False))
        print('DONE elapsed_seconds',round(time.monotonic()-self.start,2),'peak_GB',round(torch.cuda.max_memory_allocated()/1e9,2),flush=True)
