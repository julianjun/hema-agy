import time
import numpy as np
import torch
import torch.nn.functional as F
from .model import CFG
from . import data
from .extract import extract,subset

def balanced(y,p,n):
    den=torch.bincount(y,minlength=n)
    num=torch.bincount(y[p.argmax(1)==y],minlength=n)
    return (num[den>0]/den[den>0]).mean().item()

def linear(x,y,tr,va,k):
    """Full batch multinomial L2, unpenalized bias. Same inverse penalties for each feature."""
    u=x[tr]
    sd,avg=torch.std_mean(u,dim=0,correction=0)
    z=(x-avg)/sd.clamp_min(1e-6)
    a=z[tr].contiguous()
    b=y[tr]
    best=-1.
    w=torch.zeros((x.shape[1],k),device=x.device,requires_grad=True)
    bias=torch.zeros(k,device=x.device,requires_grad=True)
    for c in CFG['logistic_C']:
        opt=torch.optim.LBFGS([w,bias],lr=1.,max_iter=160,history_size=20,line_search_fn='strong_wolfe',tolerance_change=1e-8)
        def loss():
            opt.zero_grad()
            value=F.cross_entropy(a@w+bias,b)+w.square().sum()/(2*c*len(a))
            value.backward()
            return value
        opt.step(loss)
        with torch.no_grad():
            score=balanced(y[va],z[va]@w+bias,k)
            if score>best:
                best=score
                out=(z@w+bias).softmax(1).cpu().numpy()
                chosen=dict(C=c,val_BA=score,iterations=opt.state[w]['n_iter'])
    return out,chosen

def mix(x,y,tr,va,k):
    # Four trainable logits on the same four layers. No gradients enter the backbone.
    a=x[tr]
    sd,mu=torch.std_mean(a,dim=0,correction=0)
    z=(x-mu)/sd.clamp_min(1e-6)
    coef=torch.zeros(4,device=x.device,requires_grad=True)
    head=torch.nn.Linear(768,k).cuda()
    opt=torch.optim.AdamW([coef,*head.parameters()],lr=.003,weight_decay=1.e-4)
    best=-1.
    ids=tr.nonzero().flatten()
    def pred(x):return head((x*coef.softmax(0)[None,:,None]).sum(1))
    for _ in range(12):
        for j in ids[torch.randperm(len(ids),device=x.device)].split(512):
            opt.zero_grad()
            F.cross_entropy(pred(z[j]),y[j]).backward()
            opt.step()
        with torch.no_grad():
            s=balanced(y[va],pred(z[va]),k)
            if s>best:
                best=s
                alpha=coef.softmax(0).clone()
    return (x*alpha[None,:,None]).sum(1),alpha.cpu().tolist()

def knn(x,y,tr,te,k):
    z=F.normalize(x,dim=1)
    a=z[tr].T.contiguous()
    b=y[tr]
    preds=[]
    for part in z[te].split(1024):
        nn=(part@a).topk(CFG['knn'],dim=1).indices
        preds.append(F.one_hot(b[nn],num_classes=k).float().mean(1))
    res=np.zeros((len(y),k),np.float32)
    res[te.cpu().numpy()]=torch.cat(preds).cpu().numpy()
    return res
def classify(rep,name,rs,x,mode='base',attribute=None,aux=False,targets=None):
    groups={}
    for r in rs:
        part=r['part']
        prev=groups.setdefault(r['group'],part)
        assert prev==part,(name,prev,part)
    parts=np.array([r['part'] for r in rs])
    if targets is None:targets=sorted(set(parts)-{'train','val'})
    raw=np.array([r['att'][attribute] if attribute else r['y'] for r in rs])
    labels,y=np.unique(raw,return_inverse=True)
    k=len(labels)
    assert set(y[parts=='train'])==set(range(k))
    yt=torch.as_tensor(y,dtype=torch.long,device='cuda')
    tr,va=[torch.as_tensor(parts==s,device='cuda') for s in ['train','val']]
    assert tr.any() and va.any()
    choices={'cls':x['cls'].cuda().float()}
    terms=[('patch','cls')]
    if mode=='depth':
        choices.update({s:x[s].cuda().float() for s in ('last4','L6','L9','L11')})
        terms=[(s,'cls') for s in ('last4','L6','L9','L11','learned')]
    else:choices['patch']=x['patch'].cuda().float()
    if mode=='spatial':
        choices.update({s:x[s].cuda().float() for s in ('soft','trim','random')})
        terms=[('soft','patch'),('trim','random'),('trim','patch'),('soft','cls'),('trim','cls'),('patch','cls'),('random','cls')]
        rep.log(name,mean_removed=x['removed'].float().mean().item(),all_zero=int(x['zero'].sum()))
    if aux:
        terms=[('knn_patch','knn_cls'),('concat','cls'),('pca','cls')]
        join=torch.cat([choices['cls'],choices['patch']],dim=1)
        z=join-join[tr].mean(0)
        cov=z[tr].T@z[tr]
        choices.update(concat=join,pca=z@torch.linalg.eigh(cov)[1][:,-768:])
    probs={}
    if mode=='depth':
        xx=torch.stack([x[s] for s in ('L9','L10','L11','cls')],dim=1).cuda().float()
        choices['learned'],alpha=mix(xx,yt,tr,va,k)
        rep.log(name,layer_weights=alpha)
        del xx
    for method,z in choices.items():
        if aux and method in ('cls','patch'):
            probs['knn_'+method]=knn(z,yt,tr,~(tr|va),k)
            if method=='patch':continue
        prob,fit=linear(z,yt,tr,va,k)
        probs[method]=prob
        rep.tables['fits'].append(dict(task=name,method=method,**fit))
    for t in targets:
        test=parts==t
        key=name+('_'+t if len(targets)>1 else '')+('_aux' if aux else '')
        def report(mask,n):
            rep.record(n,[r for r,v in zip(rs,mask) if v],labels,y[mask],{m:q[mask] for m,q in probs.items()},terms,examples=not aux)
        report(test,key)
        if attribute in ('cytoplasm_vacuole','chromatin_density') and not aux:
            report(test&np.array([r['y']=='Monocyte' for r in rs]),key+'_mono')
    if len(targets)==2:
        m=' - '.join(terms[0])
        suffix='_aux' if aux else ''
        rep.combine(name+'_shift'+suffix,[(name+'_'+v+suffix,m) for v in ['wbc','ku']],[1,-1])

def run(net,rep,job):
    mode={4:'depth',5:'spatial'}.get(job,'base')
    def evaluate(name,rows,feat,aux=False):
        if name=='blood':
            rs,x=subset(rows,feat,np.array([a['y']!='BNE' for a in rows]))
            classify(rep,'five',rs,x,mode,aux=aux,targets=['wbc','ku'])
            if job==1:classify(rep,'six',rows,feat,mode,aux=aux,targets=['wbc','ku'])
        elif name=='att' and job==5:
            for j,area in enumerate(('background','cytoplasm','nucleus','platelet','red_cell','vacuole')):
                base=feat['area'][:,j]
                top=feat['top'][:,j]
                rep.log('mask_'+area,n=len(rows),area=float(base.mean()),high_norm=float(top.mean()),excess_pp=float((top-base).mean()*100))
        elif name=='att':
            keys=list(rows[0]['att'])
            for k in keys: classify(rep,'att_'+k,rows,feat,mode,k,aux)
            for term in (['knn_patch - knn_cls','concat - cls','pca - cls'] if aux else ['patch - cls']):
                rep.combine('att_macro'+('_aux' if aux else ''),[('att_'+k+('_aux' if aux else ''),term) for k in keys])
        else: classify(rep,name,rows,feat,mode,aux=aux)
    queue={1:['blood','matek'],2:['att','cyto'],4:['blood','bone'],5:['att','blood','bone']}[job]
    staged=[]
    for ds in queue:
        raw=getattr(data,'attributes' if ds=='att' else ds)()
        if job in (4,5) and ds=='blood':raw=[r for r in raw if r['y']!='BNE']
        if job==5 and ds=='att':raw=[r for r in raw if r['part']=='test']
        rs,x=extract(net,ds,raw,mode)
        rep.log(ds,excluded=len(raw)-len(rs),eligible=len(rs))
        evaluate(ds,rs,x)
        if job in (1,2):staged.append((ds,rs,x))
        del raw,rs,x
    if job in (1,2) and time.monotonic()-rep.start<CFG['target_minutes']*60:
        # Optional block starts only after every core contrast. No interruption once begun.
        for ds,rows,x in staged:evaluate(ds,rows,x,True)
