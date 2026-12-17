"""E3 probes. Fixed regularization; all fits and reference images use train only."""
from common import *
from aug import balanced
from views import TF
from concurrent.futures import ProcessPoolExecutor
def probe(folder,key,x,y,tr,te,identity,labels):
    clf=LogisticRegression(C=1.,max_iter=1000).fit(norm(x[tr]),y[tr])
    assert np.array_equal(clf.classes_,np.arange(len(labels)))
    result=[]
    for v,z in te.items():
        test=identity[0]
        prob=clf.predict_proba(norm(z))
        row=scores(folder,key+'__'+v,labels,identity[1],y[test],prob)
        result.append(dict(task=key,view=v,**row))
    return result

def domain(task,nets):
    sets=six if task=='six' else devices
    tag='five' if task=='six' else 'label'
    groups=balanced(six,'train',tag) if task=='six' else {d:ids(d,'train') for d in sets}
    idx={d:np.r_[groups[d],fiveids(d,'test')] for d in sets}
    reference=prototype(sets[0],groups[sets[0]])
    manifest=[];feats=defaultdict(list)
    for d in sets:
        for i in idx[d]:
            r=meta(d)[i];manifest.append(dict(dataset=d,index=i,id=r['id'],split=r['split'],label=r[tag]))
        for b in batches(idx[d],160):
            x=get(d,b);z=transfer(*fit(x),reference,224)
            for m,net in nets.items():
                for v,q in [('clean',x),('uniform',z)]:
                    feats[m,v].append(encode(net,q).cpu().numpy())
        print(task,d,len(idx[d]))
    table(out/f'{task}_manifest.csv',manifest)
    rows=[]
    train=np.array([r['split']=='train' for r in manifest])
    tr=np.flatnonzero(train);te=np.flatnonzero(~train)
    for (m,v),a in feats.items():
        x=np.concatenate(a)
        np.save(out/f'{task}_{m}_{v}.npy',x)
        for key in ['label','dataset']:
            names=sorted(set(r[key] for r in manifest))
            y=np.array([names.index(r[key]) for r in manifest])
            rows.extend(probe(out/'raw',task+'_'+m+'_'+key,x,y,tr,{v:x[te]},(te,te),names))
    table(out/f'{task}.csv',rows)

def hist(x):
    vals=[]
    for a in x:
        z=cv2.cvtColor(a,cv2.COLOR_RGB2LAB)
        vals.append(np.concatenate([np.bincount(b[:,:,k].ravel()//8,minlength=32) for b in [a,z] for k in range(3)]))
    return np.array(vals,np.float32)
def color(d,nets):
    tr=fiveids(d,'train') if d=='Ace' else ids(d,'train')
    te=fiveids(d,'test') if d=='Ace' else ids(d,'test')
    names=sorted({r['label'] for r in meta(d)})
    y=np.array([names.index(r['label']) for r in meta(d)])
    reference=prototype('Ra',fiveids('Ra','train'))
    h=np.zeros((len(y),192),np.float32)
    for b in batches(np.r_[tr,te],128):h[b]=hist(imgs(d)[b])
    rows=probe(out/'raw',d+'_hist',h,y,tr,{'clean':h[te]},(te,te),names)
    for m,net in nets.items():
        x=np.empty((len(y),net.num_features if hasattr(net,'num_features') else net.embed_dim),np.float32)
        x[tr]=features(net,d,tr)
        variants=defaultdict(list)
        for b in batches(te,128):
            z=get(d,b)
            for v,t in [('clean',z),('gray',TF.rgb_to_grayscale(z.permute(0,3,1,2),3).permute(0,2,3,1)),
                        ('solar',torch.where(z>=128,255-z,z)),('physical',transfer(*fit(z),reference,224,False))]:
                variants[v].append(encode(net,t).cpu().numpy())
            for deg in [-90,-36,36,90]:
                u=TF.adjust_hue(z.permute(0,3,1,2),deg/360).permute(0,2,3,1)
                variants[str(deg)].append(encode(net,u).cpu().numpy())
        rows.extend(probe(out/'raw',d+'_'+m,x,y,tr,{v:np.concatenate(a) for v,a in variants.items()},(te,te),names))
        table(out/f'{d}.csv',rows);print('color',d,m)
def work(spec):
    gpu,task=spec
    torch.cuda.set_device(gpu)
    nets={m:build(m) for m in models[:5]}
    if task in ['Ace','KU']:color(task,nets)
    else:domain(task,nets)
if __name__=='__main__':
    with ProcessPoolExecutor(4) as pp:list(pp.map(work,enumerate(['six','devices','KU','Ace'])))
