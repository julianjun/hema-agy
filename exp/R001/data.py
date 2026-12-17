"""Reproducible parent IDs and lossless RGB / integer-label caches."""
from audit import *
import cv2,tarfile,random,sys,hashlib
from collections import Counter,defaultdict
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
cv2.setNumThreads(1)
unpack=next(Path('runs/R001/E1').glob('*unpack'))
FIVE=['basophil','eosinophil','lymphocyte','monocyte','neutrophil']
def mature(label):
    for i,ls in enumerate([['basophil','basophile','bas','ba','segmented basophil'],['eosinophil','eosinophile','eos','eo','segmented eosinophil','band eosinophil'],['lymphocyte','lyt','ly','mature lymphocyte'],['monocyte','mon','mo'],['neutrophil','neutrophile band','neutrophile segment','band neutrophil','segmented neutrophil','neutrophil band','neutrophil segmented','ngb','ngs','bne','sne','pnn']]):
        if label.lower().replace('_',' ') in ls:return FIVE[i]
    return ''
def split(rs,fraction,d=None):
    rng=random.Random(20261217)
    groups={r[0]:r[7] for r in rs}
    if d:
        parent={k:k for k in groups.values()}
        def rep(k):
            while parent[k]!=k:k=parent[k]
            return k
        for line in open('runs/_dedup/'+d+'/near.tsv'):
            a,b=line.split()[:2]
            if a in groups and b in groups:parent[rep(groups[a])]=rep(groups[b])
        groups={k:rep(v) for k,v in groups.items()}
    units=defaultdict(list)
    for r in rs:units[groups[r[0]]].append(r)
    cells=defaultdict(list)
    for unit in units.values():cells[unit[0][4]].append(unit)
    target=round(len(rs)*fraction)
    order=sorted(cells,key=lambda k:sum(map(len,cells[k])))
    for j,k in enumerate(order):
        units=cells[k]
        rng.shuffle(units)
        units.sort(key=len,reverse=True)
        left=target if j==len(order)-1 else round(sum(map(len,units))*fraction)
        for unit in units:
            use=left>=len(unit)
            for r in unit:r[3]='test' if use else 'train'
            if use:left-=len(unit);target-=len(unit)
    assert target==0,target
def record(r,**kw):
    i,a,n,s,y,w,h,key,_=r
    return dict(id=i,archive=a,file=n,split=s,label=y,five=mature(y),parent=key,width=w,height=h,**kw)
def wbace():
    wb=rows('wbcatt-plus')
    wbmap={Path(r[2]).name.replace('_ccrop',''):r for r in wb}
    ace=rows('acevedo-pbc')
    extra=[r for r in ace if not mature(r[4])]
    split(extra,.3)
    test={r[7] for r in wb if r[3]=='test'}
    omit={r[0] for r in wb if r[7] in test and r[3]!='test'}
    pairs=[]
    for r in ace:
        if mature(r[4]):
            w=wbmap[Path(r[2]).name]
            if w[0] in omit:continue
            assert mature(w[4])==mature(r[4])
            r[3]=w[3]
            pairs.append(record(r,wb=w[0]))
        else:pairs.append(record(r,wb=''))
    assert len(omit)==6
    return {'Ace':pairs,'WB':[record(r) for r in wb if r[0] not in omit]}
def segraab():
    rez=[]
    for s in ['Train','Test']:
        for p in sorted((unpack/(s+'_GT_bmp')).glob('*.bmp')):
            a=cv2.imread(str(p),0)
            if (a==100).any():
                im=unpack/(s+'_bmp')/p.name
                rez.append(dict(id=p.stem,archive='',file=str(im),mask=str(p),label='',five='',split=s.lower(),parent=p.stem))
    assert Counter(r['split'] for r in rez)=={'train':739,'test':188}
    return rez
def mainsets():
    data=wbace()
    ku=[r for r in rows('ku-optofil-pbc') if r[3]]
    pat={r['image_name']:r for r in csv.DictReader(open(root/ku[0][1].replace('dataset.zip','metadata_with_patient_level_splits.csv')))}
    data['KU']=[record(r,patient=pat[Path(r[2]).name]['patient_id']) for r in ku]
    assert all(pat[Path(r[2]).name]['split'].replace('validation','val')==r[3] for r in ku)
    assert len({(r['patient'],r['split']) for r in data['KU']})==276
    data['RG']=segraab()
    for num in [1,2]:
        q=[r for r in rows('sslseg') if f'Dataset {num}/' in r[2]]
        split(q,.3,'sslseg')
        data['D'+str(num)]=[record(r) for r in q]
    aml=rows('aml-matek')
    split(aml,.2)
    data['AML']=[record(r) for r in aml]
    return data
@lru_cache(None)
def archive(a):
    if a.endswith('.tar'):return tarfile.open(root/a)
    return zipfile.ZipFile(root/a)
@lru_cache(None)
def inner(a,k):
    return zipfile.ZipFile(BytesIO(archive(a).read(k)))
def read(a,n):
    if not a:return Path(n).read_bytes()
    if a.endswith('.rar'):return (unpack/n).read_bytes()
    if a.endswith('.sums'):return ((root/a).parent/n).read_bytes()
    if a.endswith('.tar'):return archive(a).extractfile(n).read()
    if '!' in n:
        k,f=n.split('!')
        return inner(a,k).read(f)
    if a.endswith('.zip'):return archive(a).read(n)
    return (root/a/n).read_bytes()
def decode(b):
    x=cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_COLOR)
    if x is None:return np.asarray(Image.open(BytesIO(b)).convert('RGB'))
    return x[:,:,::-1]
def load(d,r):
    a,n=r['archive'],r['file']
    x=decode(read(a,n))
    y=None
    if d=='RG':
        m=cv2.imread(r['mask'],0)
        y=(m==255).astype('uint8')+2*(m==100).astype('uint8')
    if d in ('D1','D2','WB'):
        m=np.asarray(Image.open(BytesIO(read(a,n[:-3]+'png' if d!='WB' else n[:-4]+'_mask.png'))))
        if m.ndim==3:m=m[:,:,0]
        y=m if d=='WB' else ((m>0).astype('uint8')+(m>192).astype('uint8'))
        if d=='WB':assert m.max()<=5,np.unique(m)
    if 'bbox' in r:
        l,t,u,v=r['bbox']
        x=x[t:v,l:u]
    if y is not None:assert y.shape==x.shape[:2],(d,n,y.shape,x.shape)
    return x,y

def check(d,rs):
    seen={}
    for r in rs:
        k=r['parent']
        assert seen.setdefault(k,r['split'])==r['split'],(d,r['id'],r['file'],seen[k],r['split'])
    print(d,len(rs),Counter(r['split'] for r in rs),Counter(r['five'] for r in rs))
def save(d,rs,loader=load):
    check(d,rs)
    (out/(d+'.json')).write_text(json.dumps(rs,ensure_ascii=False))
    x,y=loader(d,rs[0])
    print(d,'first',x.shape,np.unique(y) if y is not None else '')
    n=512 if y is not None else 224
    def alloc(key,shape):
        return np.lib.format.open_memmap(out/(d+key+'.npy'),mode='w+',dtype='uint8',shape=(len(rs),n,n)+shape)
    images=alloc('',(3,))
    masks=alloc('_mask',()) if y is not None else None
    for i,r in enumerate(rs):
        x,y=loader(d,r)
        images[i]=cv2.resize(x,(n,n),interpolation=cv2.INTER_CUBIC)
        if masks is not None:masks[i]=cv2.resize(y,(n,n),interpolation=cv2.INTER_NEAREST)
        if i%10000==9999:print(d,i+1)
    images.flush()
    if masks is not None:masks.flush()
    (out/(d+'.ok')).touch()
    print('ready',d)
def job(kv):
    save(*kv)
if __name__=='__main__':
    data=mainsets()
    data.pop('D2')
    data['Ace']=[r for r in data['Ace'] if r['five']]
    data['AML']=[r for r in data['AML'] if r['five'] and r['split']=='train']
    data['Raabin']=[record(r) for r in rows('raabin-wbc') if r[3]=='train' and r[0] not in sys.argv[1:]]
    for d,rs in data.items():
        check(d,rs)
        for r in (rs[0],rs[len(rs)//2],rs[-1]):
            x,y=load(d,r)
            print(d,r['label'],x.shape,np.unique(y) if y is not None else '')
    if '--smoke' not in sys.argv:
        archive.cache_clear();inner.cache_clear()
        with ProcessPoolExecutor(7) as pool:list(pool.map(job,data.items()))
