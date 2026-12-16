"""Frozen single-cell comparisons. Patient, not cell, is the resampling and split unit."""
from collections import defaultdict,Counter
import time, copy
import numpy as np
import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence
from sklearn.model_selection import train_test_split,StratifiedKFold
from .model import CFG
from . import data
from .extract import extract
from .classify import balanced

class Head(nn.Module):
    def __init__(self,classes,att):
        super().__init__()
        self.att=att
        if att:
            self.gates=nn.Linear(768,2*CFG['bag_hidden'])
            self.score=nn.Linear(CFG['bag_hidden'],1,bias=False)
        self.fc=nn.Linear(768,classes)
    def forward(self,x,valid):
        if self.att:
            v,u=self.gates(x).chunk(2,-1)
            scores=self.score(v.tanh()*u.sigmoid()).squeeze(-1).float()
            w=scores.masked_fill(~valid,-torch.inf).softmax(1)
        else:
            w=valid.float()/valid.sum(1,keepdim=True)
        return self.fc((w.unsqueeze(1)@x).squeeze(1))

def train(rep,name,method,fold,values,idx,y,k,split,att):
    tr,va,te=split
    assert not (set(tr)&set(va) or set(tr)&set(te) or set(te)&set(va))
    assert len(np.unique(y[tr]))==k and len(np.unique(y[va]))==k
    torch.manual_seed(CFG['seed'])
    rng=np.random.default_rng(CFG['seed'])
    mod=Head(k,att).cuda()
    opt=torch.optim.AdamW(mod.parameters(),lr=CFG['mil_lr'],weight_decay=CFG['weight_decay'])
    yy=torch.tensor(y,device='cuda',dtype=torch.long)
    batch_size=CFG['mil_batch']
    def each(ids):
        for start in range(0,len(ids),batch_size):
            ind=ids[start:start+batch_size]
            sub=idx[ind]
            valid=sub>=0
            with torch.autocast('cuda',dtype=torch.bfloat16):
                pred=mod(values[sub.clamp_min(0)].float(),valid)
            yield pred.float(),yy[ind]
    best,chosen=-1.,0
    for epoch in range(CFG['mil_epochs']):
        mod.train()
        for logits,gold in each(rng.permutation(tr)):
            opt.zero_grad(set_to_none=True)
            loss=nn.functional.cross_entropy(logits,gold)
            loss.backward()
            opt.step()
        mod.eval()
        with torch.no_grad():
            pv=torch.cat([pred for pred,_ in each(va)])
            val=balanced(yy[va],pv,k)
            if val>best:
                best=val
                state=copy.deepcopy(mod.state_dict())
                chosen=epoch+1
        if epoch+1-chosen>=CFG['mil_patience']:break
    mod.load_state_dict(state)
    rep.tables['fits'].append(dict(task=name,method=method,fold=fold,epochs=epoch+1,best_epoch=chosen,val_BA=best,n_train=len(tr),n_val=len(va),n_test=len(te),parameters=sum(p.numel() for p in mod.parameters())))
    with torch.no_grad():
        return torch.cat([pred for pred,_ in each(te)]).softmax(1).cpu().numpy()

def bags(name,rows,feats):
    groups=defaultdict(list)
    for i,a in enumerate(rows):groups[a['group']].append(i)
    assert all(len({(rows[i]['part'],rows[i]['y']) for i in ids})==1 for ids in groups.values())
    records=[{k:rows[ids[0]][k] for k in ('group','part','y','coarse') if k in rows[ids[0]]} for ids in groups.values()]
    print(name,'bags',len(records),Counter(r['y'] for r in records),flush=True)
    return records,list(groups.values()),feats,{a['md'] for a in rows}

def evaluate(rep,name,cohorts,job,task='cross'):
    # Transform labels explicitly for each clinical task. Never treat different diagnoses as a single outcome.
    patients=[]
    subsets=[]
    offsets=[]
    offset=0
    for rows,ids,z,_ in cohorts:
        offsets.append(offset)
        for a,b in zip(rows,ids):
            who=a['group']
            lab=a['y']
            part=a['part']
            if name=='sidhom' and who.startswith('hehr-'):
                if lab=='control':continue
                lab='APL' if lab=='PML_RARA' else 'AML'
            elif name=='caito':
                lab='donor' if lab in ('control','Stem cell donor') else 'AML'
            elif name=='caito_internal':lab=a['coarse']
            if task=='cross':
                part='dev' if who.startswith('hehr-') else 'test'
            if task=='time':
                part={'Discovery':'dev','Validation':'test'}[part]
            patients.append(dict(group=who,y=lab,part=part))
            subsets.append(np.array(b)+offset)
        offset+=len(z['cls'])
    assert len({a['group'] for a in patients})==len(patients)
    parts=np.array([a['part'] for a in patients])
    lab,y=np.unique([a['y'] for a in patients],return_inverse=True)
    ids=np.arange(len(y))
    if task=='five':
        folds=list(StratifiedKFold(5,shuffle=True,random_state=CFG['seed']).split(ids,y))
    elif task=='bm':
        folds=[(ids[parts!=str(i)],ids[parts==str(i)]) for i in range(5)]
    elif task=='fixed':
        folds=[]
    else:
        folds=[(ids[parts=='dev'],ids[parts=='test'])]
    splits=[]
    if task=='fixed':splits.append(tuple(ids[parts==s] for s in ('train','val','test')))
    for dev,te in folds:
        tr,va=train_test_split(dev,test_size=.2,stratify=y[dev],random_state=CFG['seed'])
        splits.append((np.sort(tr),np.sort(va),te))
    test=np.sort(np.concatenate([t[2] for t in splits]))
    assert len(set(test))==len(test)
    print('protocol',name,lab,'test counts',np.bincount(y[test]),flush=True)
    rep.log(name,task_groups=len(patients),groups_test=len(test),cells=sum(map(len,subsets)),n_folds=len(splits))
    probs={}
    variants=['cls','sphere','even','shuffle'] if job==8 else ['cls','patch','last4']
    for method in variants:
        arr=torch.cat([v[2][method] for v in cohorts],dim=0).reshape(-1,768)
        ratio=len(arr)//offset
        ix=pad_sequence([torch.from_numpy((s[:,None]*ratio+np.arange(ratio)).ravel()) for s in subsets],batch_first=True,padding_value=-1).cuda()
        values=arr.cuda()
        for attention in ([True] if job==8 else [False,True]):
            key=method if job==8 else method+('_ab' if attention else '_avg')
            pred=np.full((len(y),len(lab)),np.nan)
            for i,split in enumerate(splits):
                pred[split[2]]=train(rep,name,key,i,values,ix,y,len(lab),split,attention)
            probs[key]=pred[test]
        del values,arr,ix
    if job==8:terms=[('sphere',m) for m in ['cls','even','shuffle']]
    else:
        terms=[]
        for m in ('patch','last4'):
            terms.extend([(m+'_avg','cls_avg'),(m+'_ab','cls_ab'),(m+'_ab','cls_ab',m+'_avg','cls_avg'),(m+'_avg','cls_ab')])
        terms.extend([(m+'_ab',m+'_avg') for m in ['cls','patch','last4']])
    rep.record(name,[patients[i] for i in test],lab,y[test],probs,terms,patient=True)

def run(net,rep,job):
    mode='sphere' if job==8 else 'base'
    def encode(name,load,expected):
        rs=load()
        keep,x=extract(net,name,rs,mode)
        rep.log(name,eligible=len(keep),excluded=len(rs)-len(keep))
        result=bags(name,keep,x)
        assert len(result[0])==expected,(name,len(result[0]),expected)
        return result
    src=encode('hehr',data.hehr,189)
    sid=encode('sidhom',data.sidhom,106)
    assert not src[3]&sid[3]
    evaluate(rep,'sidhom',[src,sid],job)
    cai=encode('caito',data.caito,136)
    assert not src[3]&cai[3]
    evaluate(rep,'caito',[src,cai],job)
    del src
    hm=encode('haemo',data.haemo,344)
    evaluate(rep,'haemo',[hm],job,'fixed')
    del hm
    bm=encode('bm49',lambda:data.marrow(True),369)
    evaluate(rep,'bm49',[bm],job,'bm')
    del bm
    if job==8:
        rs=[a for a in data.attributes() if a['part']=='test']
        _,x=extract(net,'att',rs,'sphere')
        rep.log('anatomy',n=len(x['ari']),**dict(zip(['ARI','purity','shuffled_ARI','shuffled_purity'],x['ari'].mean(0).tolist())))
    if time.monotonic()-rep.start<CFG['target_minutes']*60:
        evaluate(rep,'sidhom_internal',[sid],job,'time')
    if time.monotonic()-rep.start<CFG['target_minutes']*60:
        other=encode('caito_rest',lambda:data.caito(True),273)
        assert not cai[3]&other[3]
        evaluate(rep,'caito_internal',[cai,other],job,'five')
