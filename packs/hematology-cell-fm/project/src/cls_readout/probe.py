"""Card 7: frozen minibatches shared by all independent heads and attributes."""
import math,copy
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from .model import CFG
from . import data
from .classify import balanced
from .extract import maskmass,tensor_noise

class SameSize(nn.Module):
    """Allocate only free entries. Uniformly spaced remaining entries are fixed at zero."""
    def __init__(self,n,total):
        super().__init__()
        h=math.ceil((total-n)/(768+n))
        need=total-h*n-n
        self.h=h
        free=(torch.arange(need,dtype=torch.long)*(768*h))//need
        self.register_buffer('free',free)
        self.w=nn.Parameter(torch.empty(need).uniform_(-1/768**.5,1/768**.5))
        self.out=nn.Linear(h,n)
    def forward(self,x):
        w=x.new_zeros(self.h*768).scatter(0,self.free,self.w)
        return self.out(F.gelu(F.linear(x,w.view(self.h,768))))

class Probes(nn.Module):
    def __init__(self,k):
        super().__init__()
        self.cls=nn.Linear(768,k)
        self.single=nn.ModuleDict({'q':nn.Linear(768,1,bias=False),'out':nn.Linear(768,k)})
        self.ep=nn.ModuleDict({'q':nn.Linear(768,4,bias=False),'v':nn.Linear(768,192,bias=False),'out':nn.Linear(192,k)})
        nn.init.normal_(self.ep['q'].weight,std=.02)
        self.mlp=SameSize(k,sum(x.numel() for x in self.ep.parameters()))
        self.sizes={name:sum(x.numel() for x in m.parameters()) for name,m in self.named_children()}
        assert self.sizes['cls']+768==self.sizes['single'] and self.sizes['mlp']==self.sizes['ep']
    def forward(self,c,p):
        a=self.single['q'](p).transpose(1,2).softmax(-1)
        q=(self.ep['q'](p).transpose(1,2)/math.sqrt(768)).softmax(-1)
        # Projection is linear; each query selects its own 48 rows from the shared 192-row V.
        v=torch.einsum('bqd,qed->bqe',q@p,self.ep['v'].weight.view(4,48,768)).flatten(1)
        return {'cls':self.cls(c),'single':self.single['out']((a@p).squeeze(1)),
                'ep':self.ep['out'](v),'mlp':self.mlp(c)},q

def probe(rep,net,name,rs):
    data.print_counts(name,rs)
    assert len({(r['group'],r['part']) for r in rs})==len({r['group'] for r in rs})
    keys=list(rs[0]['att']) if name=='att' else ['label']
    maps={k:np.unique([r['att'][k] if k!='label' else r['y'] for r in rs],return_inverse=True) for k in keys}
    splits=[[i for i,r in enumerate(rs) if r['part']==s] for s in ('train','val','wbc' if name=='five_wbc' else 'test')]
    train,valid,test=[[rs[i] for i in idx] for idx in splits]
    labels={k:m[0] for k,m in maps.items()}
    ys={k:[torch.as_tensor(y[idx],device='cuda') for idx in splits] for k,(_,y) in maps.items()}
    heads=nn.ModuleDict({k:Probes(len(labels[k])) for k in keys}).cuda()
    opts={k:{m:torch.optim.AdamW(mod.parameters(),lr=CFG['probe_lr'],weight_decay=CFG['weight_decay']) for m,mod in heads[k].named_children()} for k in keys}
    best={(k,m):(-1.,0,None) for k in keys for m in opts[k]}
    train_l=data.loader(train,True)
    val_l=data.loader(valid)
    def scores(it,examples,audit=False):
        preds={(k,m):[] for k in keys for m in opts[k]}
        order=[]
        mapsums={k:[] for k in keys}
        heads.eval()
        with torch.no_grad():
            for idx,ims in it:
                good=idx>=0
                if not good.any():continue
                idx=idx[good]
                order.extend(idx.tolist())
                c,p,_,_=net(ims[good])
                if audit:
                    rows=[examples[i] for i in idx.tolist()]
                    masks=maskmass(rows)
                    rec=tensor_noise(rows).argsort(1)
                    ref=masks.gather(1,rec[:,:,None].expand(-1,-1,6))
                for k,h in heads.items():
                    outputs,q=h(c,p)
                    for m,v in outputs.items():preds[k,m].append(v.softmax(1))
                    if audit:
                        mapsums[k].append(torch.stack([q@masks,q@ref,masks.mean(1,keepdim=True).expand(-1,4,-1)],1).cpu())
        if audit:
            for k in keys:
                a=torch.cat(mapsums[k],0).mean(0)
                for j in range(4):
                    for m,region in enumerate(['background','cytoplasm','nucleus','platelets','erythrocytes','vacuoles']):
                        rep.log(k,query=j+1,region=region,mass=float(a[0,j,m]),permuted=float(a[1,j,m]),area=float(a[2,j,m]))
        return order,{k:torch.cat(v) for k,v in preds.items()}
    for epoch in range(1,CFG['probe_epochs']+1):
        heads.train()
        live={t for t,(_,at,_) in best.items() if epoch-at<=CFG['probe_patience']}
        if not live:break
        steps=0
        for idx,ims in train_l:
            good=idx>=0
            if not good.any():continue
            ix=idx[good].to('cuda')
            c,p,_,_=net(ims[good])
            for k,h in heads.items():
                if not any((k,m) in live for m in opts[k]):continue
                out,_=h(c,p)
                y=ys[k][0][ix]
                for m,pred in out.items():
                    if (k,m) not in live:continue
                    opt=opts[k][m]
                    opt.zero_grad(set_to_none=True)
                    F.cross_entropy(pred,y).backward()
                    opt.step()
            steps+=1
        ids,preds=scores(val_l,valid)
        for k,m in live:
            score=balanced(ys[k][1][ids],preds[k,m],len(labels[k]))
            if score>best[k,m][0]:
                best[k,m]=(score,epoch,copy.deepcopy(getattr(heads[k],m).state_dict()))
        print('probe',name,epoch,steps,'active',len(live),'validation',[(m,round(best[keys[0],m][0],3)) for m in opts[keys[0]]],flush=True)
    del train_l
    for (k,m),(score,step,state) in best.items():
        getattr(heads[k],m).load_state_dict(state)
        rep.tables['fits'].append(dict(task=name,attribute=k,method=m,val_BA=score,best_epoch=step,parameters=heads[k].sizes[m]))
    ids,preds=scores(data.loader(test),test,name=='att')
    cases=[test[i] for i in ids]
    terms=[('ep','mlp'),('single','cls'),('ep','cls')]
    rep.log(name,train=len(train),validation=len(valid),test=len(ids))
    for k in keys:
        key=name if k=='label' else name+'_'+k
        p={m:preds[k,m].cpu().numpy() for m in opts[k]}
        y=ys[k][2][ids].cpu().numpy()
        rep.record(key,cases,labels[k],y,p,terms)
        if k in ('cytoplasm_vacuole','chromatin_density'):
            mask=np.array([a['y']=='Monocyte' for a in cases])
            rep.record(key+'_mono',[a for i,a in enumerate(cases) if mask[i]],labels[k],y[mask],{m:v[mask] for m,v in p.items()},terms)
    if name=='att':
        for term in terms:rep.combine('att_macro',[('att_'+k,' - '.join(term)) for k in keys])
def run(net,rep,job):
    probe(rep,net,'five_wbc',[r for r in data.blood() if r['y']!='BNE' and r['part']!='ku'])
    probe(rep,net,'att',data.attributes())
    probe(rep,net,'cyto',data.cyto())
