"""Write a shared private bank of native-resolution crops plus fixed 224 evaluation arrays."""
from src.t041.link import *
import math
def tiles(rr):
    d=defaultdict(list)
    for a in rr:
        if a['s']=='train':d[a['group']].append(a)
    order=sorted(d,key=lambda g:key('bm','tiles',g))
    for g in order:d[g].sort(key=lambda r:key('bm','field',r['n']))
    for j in range(C['pool']['bm']):
        g=order[j%len(order)];a=d[g][j//len(order)%len(d[g])]
        seed=key('bm','tile',a['n'],j)
        x=int(seed[:16],16)%(a['w']-223);y=int(seed[16:32],16)%(a['height']-223)
        yield a['i'],x,y
def tile_meta(a,x,y):
    b=[]
    for l,t,r,d,c,ps in a['boxes']:
        if r<=x or d<=y or l>=x+224 or t>=y+224:continue
        b.append([l-x,t-y,r-x,d-y,c,[np.asarray(p)-[x,y]for p in ps]])
    return dict(tile=[x,y],boxes=b)
def build(n):
    file=P/(n+'-bank.json')
    if file.exists():return load(file)
    rr=load(P/(n+'-locked.json'))
    ts=defaultdict(list)
    if n=='bm':
        for i,x,y in tiles(rr):ts[i].append((x,y))
    evals=[];train=[];mom=np.zeros((4,4));ph=[];thumbs=[]
    pack=np.memmap(P/(n+'.pack'),np.uint8,'r')
    od=-np.log10((np.arange(256)+1.)/256.)
    def work(a):
        pos,k=a['addr'];buf=pack[pos:pos+k]
        val=a['s']!='train' or a.get('probe') or n in ['bm','att']
        if not val and not a.get('pre'):return None
        img=decode(buf)
        assert sha(img.tobytes())==a['px']
        ev=resize(img) if val else None
        def train_items():
            if not a.get('pre'):return
            if n=='bm':
                for x,y in ts[a['i']]:
                    t=np.ascontiguousarray(img[y:y+224,x:x+224])
                    yield t,encode(t),tile_meta(a,x,y)
            else:yield img,buf,{}
        tt=[]
        for x,b,meta in train_items():
            # Deterministic, regular pixel grid from every selected training image.
            step=max(1,min(x.shape[:2])//48)
            xx=od[x[::step,::step]].reshape(-1,3)
            xx=np.column_stack([xx,np.ones(len(xx))])
            if n=='bm':
                h,th=fingerprint(x);meta.update(px=sha(x.tobytes()),ph=h,thumb=th)
            tt.append((b,meta,xx.T@xx))
        return a,ev,tt
    with (P/(n+'.train')).open('wb',buffering=8<<20) as tr,(P/(n+'.eval')).open('wb',buffering=8<<20) as evf:
        for out in parallel(work,rr,8,32):
            if out is None:continue
            a,ev,tt=out
            row=dict(src=n,**{k:a[k] for k in ('n','i','group','y','s','probe','attrs','colour','pair','crop','px','ph') if k in a})
            if ev is not None:
                evf.write(ev.tobytes());evals.append(row)
            for b,m,q in tt:
                if 'thumb'in m:thumbs.append(m.pop('thumb'))
                m.update(addr=[tr.tell(),len(b)])
                train.append({**row,**m});tr.write(b);mom+=q
    if n=='bm':
        (P/'tiles.thumb').write_bytes(b''.join(thumbs))
    save(P/(n+'-eval.json'),evals)
    save(P/(n+'-train.json'),train)
    out=dict(src=n,n=len(train),eval=len(evals),moment=mom)
    save(file,out);log('bank',n,len(train),len(evals));return out

def tile_check(train):
    # Same Hamming candidate test as in link.py. Already locked holdouts have priority.
    t=[r for r in train if r['src']=='bm'];test=[];th=[]
    for n in SOURCES:
        rr=load(P/(n+'-locked.json'))
        ids=[r['i']for r in rr if r['s']!='train']
        test.extend((r['ph'],r['px'])for r in rr if r['s']!='train')
        th.append(np.memmap(P/(n+'.thumb'),np.uint8,'r').reshape(-1,1024)[ids])
    held_px={p for _,p in test}
    assert not any(r['px'] in held_px for r in t)
    ph=np.array([r['ph']for r in t]+[h for h,_ in test],'<u8')
    pairs=np.frombuffer(subprocess.run([str(P/'near')],input=ph.tobytes(),capture_output=True,check=True).stdout,'<i4').reshape(-1,2)
    a=np.fromfile(P/'tiles.thumb',np.uint8).reshape(-1,1024);b=np.concatenate(th)
    for i,j in pairs[(pairs[:,0]<len(t))&(pairs[:,1]>=len(t))]:
        assert np.corrcoef(a[i],b[j-len(t)])[0,1]<C['near_corr']
    assert len(set(r['px']for r in t))==len(t)

if __name__=='__main__':
    lock=load(P/'locked.json');assert lock['approval']==C['approval']
    data=list(parallel(build,['rab','att','krd','pcm','bm','ace','cyto','matek','leuk','camera','bmc','ku','rabc','hehr','wbc','hrls'],4))
    train=[a for n in C['pool']for a in load(P/(n+'-train.json'))]
    tile_check(train)
    q=sum(np.asarray(a['moment'])for a in data)
    q/=q[-1,-1];mean=q[:3,-1];cov=q[:3,:3]-np.outer(mean,mean)
    _,basis=np.linalg.eigh(cov)
    if np.linalg.det(basis)<0:basis[:,0]*=-1
    shift=np.minimum(.02,.1*np.sqrt(cov.diagonal()))
    save(P/'od.json',dict(mean=mean,cov=cov,basis=basis,shift=shift))
    with (P/'pool.pack').open('wb',buffering=8<<20) as w:
        import shutil
        for n in C['pool']:
            for r in train:
                if r['src']==n:r['addr'][0]+=w.tell()
            with (P/(n+'.train')).open('rb') as f:shutil.copyfileobj(f,w,8<<20)
    save(P/'train.json',train)
    summary=[dict(source=a['src'],train=a['n'],readout=a['eval'])for a in data]
    write(OUT/'samples.csv',summary)
    m=dict(total=len(train),labelled=sum(bool(a['y'])for a in train),contour=sum(bool(a.get('boxes'))for a in train),multi=sum(len(a.get('boxes',[]))>=2 for a in train))
    save(OUT/'metrics.json',dict(overall=m));log(m)
    save(P/'bank.json',dict(**lock,train=sha((P/'train.json').read_bytes()),counts=m))
