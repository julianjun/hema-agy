"""E1 directed transfer; same source validation fold for each fitted LR."""
from domain import *
from itertools import product
from functools import lru_cache

def folder():
    return next(R.glob('E1/*-transfer'))
@lru_cache(20)
def data(d):
    idx=np.load(folder()/f'{d}_ids.npy')
    rows=[meta(d)[i] for i in idx]
    tag='five' if d in six else 'label'
    if d in low:
        names=sorted(set(r['label'] for r in meta(d)))
        y=np.array([names.index(r[tag]) for r in rows])
        return idx,names,y,None,None,np.arange(len(y)),None
    names,y,tr,va,te=partition(rows,tag)
    train=np.array([i for i,r in enumerate(rows) if r['split']=='train'])
    return idx,names,y,tr,va,te,train
def xdata(m,d,code):
    return norm(np.load(folder()/f'{d}_{m}_{code}.npy'))
def run(arg):
    m,d,gpu=arg
    torch.cuda.set_device(gpu)
    path=out/f'{m}_{d}';path.mkdir()
    idx,labels,y,tr,va,te,train=data(d)
    x=xdata(m,d,'clean')
    log=[];summary=[]
    def learn(x,tag):
        head=model_fit(x,y,tr,va,log,tag,Cs=(.1,1.,10.))
        if len(train)!=len(tr):head=LogisticRegression(C=head.C,max_iter=1000).fit(x[train],y[train])
        return head
    def record(t,variant,a,b,head):
        ti,names,ty,_,_,query,_=data(t)
        assert names==labels and len(ti)==len(b)
        for tool,prob in [('linear',head.predict_proba(b[query])),('1nn',knn(a[train],y[train],b[query],1,len(labels)))]:
            tag=t+'__'+variant+'__'+tool
            row=scores(path,tag,labels,ti[query],ty[query],prob)
            summary.append(dict(model=m,source=d,target=t,variant=variant,probe=tool,**row))
    clean=learn(x,'clean')
    record(d,'clean',x,x,clean)
    for t in assigned(d):
        b=xdata(m,t,'clean');record(t,'clean',x,b,clean)
        for method in ('lab','snmf'):
            z=xdata(m,d,method+'_'+t)
            head=learn(z,method+'_'+t)
            record(t,method+'_source',z,b,head)
            rev=xdata(m,t,method+'_'+d)
            record(t,method+'_target',x,rev,clean)
    if d=='Ra':
        names=['lymphocyte','neutrophil']
        rows=[meta(d)[i] for i in idx]
        _,y2,a,v,ta=partition(rows,'five',[r['five'] in names for r in rows])
        tb=np.flatnonzero([r['split']=='testb' for r in rows])
        head=model_fit(x,y2,a,v,log,'two')
        train2=np.r_[a,v]
        head.fit(x[train2],y2[train2])
        for t,q in [('TestA',ta),('TestB',tb)]:
            for tool,prob in [('linear',head.predict_proba(x[q])),('1nn',knn(x[train2],y2[train2],x[q],1,2))]:
                row=scores(path,t+'__clean__'+tool,names,idx[q],y2[q],prob)
                summary.append(dict(model=m,source='Ra2',target=t,variant='clean',probe=tool,**row))
    table(path/'scores.csv',summary);table(path/'fit.csv',log)
    print('done',d,m,len(summary))
if __name__=='__main__':
    jobs=[(m,d,i%4) for i,(m,d) in enumerate(product(models[:5],six+devices))]
    with ProcessPoolExecutor(8) as pp:
        futures=[pp.submit(run,k) for k in jobs]
        for f in futures:f.result()
