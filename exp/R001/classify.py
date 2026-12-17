"""E4 classification reference, zero-shot pairs, and support-only adaptation."""
from common import *
from concurrent.futures import ProcessPoolExecutor
from itertools import chain
from sklearn.neighbors import NearestNeighbors
leu=[devices[0],devices[-1]]
datasets=['BMC','MLL','AML','Ra','Ace8','KU','HR','MDS','Bench','Cyto']+leu
inside=['BMC','MLL','AML','Ra']
def exclusions(d):
    if d=='BMC':return {'160681','38855'}
    if d!='Cyto':return set()
    rs=meta(d)
    sides={r['id'].split('_')[0]:r['split'] for r in rs}
    omit=set()
    near=next(R.glob('E4/*-near/Cyto.csv'))
    for row in csv.DictReader(near.open()):
        pair=[row['id1'],row['id2']]
        if set(pair)=={'47875','53866'}:continue
        omit.update(i for i in pair if sides[i]=='train')
    return omit
def allowed(d):
    omit=exclusions(d)
    return np.array([i for i,r in enumerate(meta(d)) if r['id'].split('_')[0] not in omit],int)
def extract_all(job):
    gpu,tasks=job
    torch.cuda.set_device(gpu)
    nets={m:build(m) for m in models}
    for d,shard,count in tasks:
        idx=allowed(d)
        if d=='BMC' or d=='Cyto':print(d,'excluded extra',len(meta(d))-len(idx))
        idx=np.array_split(idx,count)[shard]
        buf=defaultdict(list)
        for j in batches(idx,160):
            x=get(d,j)
            for m,net in nets.items():buf[m].append(encode(net,x).cpu().numpy())
        for m,b in buf.items():
            x=np.concatenate(b)
            assert np.isfinite(x).all()
            np.save(out/f'{d}_{m}_{shard}.npy',x)
        print('ready',gpu,d,shard,len(idx))
def cache():
    jobs=[]
    for d in datasets:
        omit=exclusions(d)
        if omit:
            (out/f'{d}_isolated.json').write_text(json.dumps(sorted(omit)))
        for k in range(4 if d=='BMC' else 2 if d=='Cyto' else 1):
            jobs.append((d,k,4 if d=='BMC' else 2 if d=='Cyto' else 1))
    slots=[[] for _ in range(4)]
    work=[0]*4
    for job in jobs:
        i=np.argmin(work);slots[i].append(job);work[i]+=len(meta(job[0]))//job[2]
    print('work',slots,work)
    with ProcessPoolExecutor(4) as pp:list(pp.map(extract_all,enumerate(slots)))

if __name__=='__main__' and sys.argv[1]=='cache':cache()
def subset(d,tag):
    src=next(R.glob('E4/*-embeddings'))
    ok=allowed(d)
    info=meta(d)
    rows=[info[i] for i in ok]
    keep=[r['split']!='testb' and bool(r[tag]) for r in rows]
    names,y,tr,va,te=partition(rows,tag,keep)
    alltrain=np.array([i for i,r in enumerate(rows) if keep[i] and r['split']=='train'])
    if d=='Ace8' and tag=='label':
        # The other three classes have no official WB validation split.
        rng=np.random.default_rng(43)
        for k in set(y[tr])-set(y[va]):
            groups=sorted({rows[i]['parent'] for i in tr if y[i]==k})
            chosen=set(rng.choice(groups,round(.12*len(groups)),replace=False))
            add=np.array([i for i in tr if rows[i]['parent'] in chosen],int)
            va=np.r_[va,add];tr=np.setdiff1d(tr,add)
    assert all(len(set(y[group]))==len(names) for group in [tr,alltrain])
    assert set(y[te])<=set(y[tr])
    return ok,names,y,tr,va,te,alltrain
def embedding(d,m):
    src=next(R.glob('E4/*-embeddings'))
    files=sorted(src.glob(f'{d}_{m}_*.npy'))
    assert len(files)==(4 if d=='BMC' else 2 if d=='Cyto' else 1)
    return norm(np.concatenate([np.load(p,mmap_mode='r') for p in files]))
def pair(d):
    if d in leu:return leu[1-leu.index(d)],'label'
    if d=='MDS':return 'BMC','five'
    if d=='BMC':return 'MDS','five'
    if d in ['AML','MLL','Ra']:return 'Ace8','five'
    return 'Ra','five'
def exemplar(x,y,train,te,labels,seed):
    rng=np.random.default_rng(seed)
    support=np.concatenate([rng.choice(train[y[train]==k],5,replace=False) for k in range(len(labels))])
    assert not np.intersect1d(te,support).size
    centers=norm(np.stack([x[support[y[support]==k]].mean(0) for k in range(len(labels))]))
    s=x[te]@centers.T
    proto=np.exp(s-s.max(1,keepdims=True));proto/=proto.sum(1,keepdims=True)
    lin=LogisticRegression(C=1.,max_iter=1000).fit(x[support],y[support])
    return support,{'proto':proto,'linear':lin.predict_proba(x[te])}
def one(job):
    d,m,gpu=job
    torch.cuda.set_device(gpu)
    dest=out/f'{m}_{d}';dest.mkdir()
    x=embedding(d,m)
    assert len(x)==len(allowed(d))
    log=[];res=[];support={}
    def emit(mode,head,seed,src,task,labels,indices,target,prob):
        code=f'{mode}_{head}_{seed}'
        assert len(indices)==len(target)==len(prob)
        row=scores(dest,code,labels,indices,target,prob)
        res.append(dict(model=m,dataset=d,domain='internal' if d in inside else 'external',mode=mode,head=head,seed=seed,source=src,task=task,**row))
        if mode in ('full','zero') and head=='linear' and d!='Bench':
            loss=-np.log(np.maximum(prob[np.arange(len(target)),target],1.e-30))
            for label,order in [('best',loss.argsort()[:16]),('worst',loss.argsort()[::-1][:16])]:
                samples=[(imgs(d)[indices[i]],f'{indices[i]} {target[i]}>{prob[i].argmax()}') for i in order]
                grid(dest/f'{code}_{label}.png',list(batches(samples,4)))
    def train(z,y,tr,va,alltr,tag):
        clf=model_fit(z,y,tr,va,log,tag,Cs=(.1,1.,10.))
        if len(alltr)!=len(tr):clf=LogisticRegression(C=clf.C,max_iter=1000).fit(z[alltr],y[alltr])
        return clf
    ok,labels,y,tr,va,te,trainall=subset(d,'label')
    print('fit',d,m,x.shape)
    clf=train(x,y,tr,va,trainall,'full')
    emit('full','linear',0,d,'label',labels,ok[te],y[te],clf.predict_proba(x[te]))
    emit('full','20nn',0,d,'label',labels,ok[te],y[te],knn(x[trainall],y[trainall],x[te],20,len(labels)))
    src,tag=pair(d)
    for mode,key in [('paired5',tag),('full5','label')]:
        ok,labels,y,tr,va,te,trainall=subset(d,key)
        if mode=='paired5':
            _,sl,sy,st,sv,_,sa=subset(src,key)
            assert sl==labels,(d,sl,labels)
            sx=embedding(src,m)
            head=train(sx,sy,st,sv,sa,'source')
            emit('zero','linear',0,src,key,labels,ok[te],y[te],head.predict_proba(x[te]))
            del sx
        for seed in (17,37,57):
            sp,probs=exemplar(x,y,trainall,te,labels,seed)
            support[f'{mode}_{seed}']=ok[sp].tolist()
            for h,p in probs.items():emit(mode,h,seed,d,key,labels,ok[te],y[te],p)
    if d=='Ra':
        names=['lymphocyte','neutrophil']
        local=[meta(d)[i] for i in ok]
        labels,y,tr,va,te=partition(local,'five',[r['five'] in names for r in local])
        tb=np.flatnonzero([r['split']=='testb' for r in local])
        assert len(tb)==2119 and set(y[tb])=={0,1}
        clf=train(x,y,tr,va,np.r_[tr,va],'testb')
        emit('testb_zero','linear',0,'Ra','two',labels,ok[tb],y[tb],clf.predict_proba(x[tb]))
    table(dest/'fit.csv',log);table(dest/'results.csv',res)
    (dest/'support.json').write_text(json.dumps(support))
    print('scored',d,m)
if __name__=='__main__' and sys.argv[1]=='score':
    tasks=[(d,m,k%4) for d in datasets for k,m in enumerate(models)]
    with ProcessPoolExecutor(10) as pp:
        fs=[pp.submit(one,j) for j in tasks]
        for f in fs:f.result()
