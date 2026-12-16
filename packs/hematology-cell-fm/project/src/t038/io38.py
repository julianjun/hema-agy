"""Release-only inputs. All sample-level intermediates stay in private scratch space."""
import os, json, hashlib, io, csv, zipfile, tarfile, re, time, random
import xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import cv2
from PIL import Image
import pyarrow.parquet as pq

ROOT=Path(os.environ['RH_PROJECT'])
P=ROOT/'scratch/t038-work'
D=Path(os.environ.get('CELL_DATA',Path.home()/'dataset'))
OUT=Path(os.environ['RH_EXP_DIR'])
BAG=P/'data'
BAG.mkdir(exist_ok=True,parents=True)
SEED=42
cv2.setNumThreads(1)

def log(*a):print(time.strftime('%F %T'),*a,flush=True)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def save(p,obj):
    p=Path(p)
    t=p.with_suffix(p.suffix+'.part')
    t.write_text(json.dumps(obj,default=lambda x:x.tolist(),ensure_ascii=False,allow_nan=False))
    t.replace(p)
def array(key):return np.load(BAG/(key+'.npy'),mmap_mode='c')
def meta(key):return load(BAG/(key+'.json'))
def store(key,shape,dtype='uint8'):
    return np.lib.format.open_memmap(BAG/(key+'.npy'),mode='w+',dtype=dtype,shape=shape)
def done(key,records):
    save(BAG/(key+'.json'),records)
    log(key,len(records),Counter(r['s'] for r in records),len({r['g'] for r in records}))
def row(s,g,y='',**kw):return dict(s=s,g=g,y=y,**kw)
def table(f):
    with f.open(encoding='utf-8-sig',newline='') as t:return list(csv.DictReader(t))
def zipbuf(p):return zipfile.ZipFile(io.BytesIO(p.read_bytes()))
def decode(b):
    x=cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
    if x is None:
        x=np.asarray(Image.open(io.BytesIO(b)).convert('RGB'))[:,:,::-1]
    return cv2.cvtColor(x,cv2.COLOR_BGR2RGB)
def gray(b):return np.array(Image.open(io.BytesIO(b)))
def size(x,n=224,mask=False):
    return cv2.resize(x,(n,n),interpolation=cv2.INTER_NEAREST if mask else cv2.INTER_LINEAR)
def crops(x,box):
    l,t,r,b=box
    crop=x[max(0,int(t)):min(len(x),int(np.ceil(b))),max(0,int(l)):min(x.shape[1],int(np.ceil(r)))]
    if not crop.size:raise ValueError('empty bounding box')
    return crop
def batchmap(fn,items,threads=10):
    with ThreadPoolExecutor(threads) as pool:
        yield from pool.map(fn,items)
class Writer:
    def __init__(self,k,n,high=True,mask=False):
        self.k=k
        self.x=store(k,(n,224,224,3))
        self.h=store(k+'-518',(n,518,518,3)) if high else None
        self.m=store(k+'-mask',(n,224,224)) if mask else None
    def put(self,i,x,m=None):
        self.x[i]=size(x)
        if self.h is not None:self.h[i]=size(x,518)
        if self.m is not None:self.m[i]=size(m,224,True)
        return sha(self.x[i].tobytes())
def validate(rs):
    for key in ('g','h','px'):
        seen={}
        for a in rs:
            if key in a:
                assert seen.setdefault(a[key],a['s'])==a['s'],('split overlap',key)
def wbca():
    p=D/'wbcatt_plus'
    data={}
    with tarfile.open(fileobj=io.BytesIO((p/'raw/pbcseg_final_v1.tar').read_bytes())) as t:
        for f in t:
            if f.isfile():data[Path(f.name).name]=t.extractfile(f).read()
    rr=table(p/'data/wbcattplus-main/wbcattplus-main/dataset_txt/pbc_attr_v1_ccrop_all.csv')
    unique={};bad=set()
    for a in rr:
        n=a['img_name']
        key=sha(data[n])
        values=(a['split'],a['label'],{k:a[k] for k in list(a)[2:-2]})
        if unique.setdefault(key,(n,values))[1]!=values:bad.add(key)
    keep=[(k,n,v) for k,(n,v) in unique.items() if k not in bad]
    assert Counter(v[0] for k,n,v in keep)=={'train':6156,'val':1028,'test':3092}
    w=Writer('att',len(keep),mask=True)
    def process(it):
        i,(k,n,(s,y,attr))=it
        mask=gray(data[n[:-4]+'_mask.png'])
        assert mask.ndim==2 and mask.max()<=5
        px=w.put(i,decode(data[n]),mask)
        return row(s,n.replace('_ccrop','').lower(),y,att=attr,h=k,px=px)
    rs=list(batchmap(process,enumerate(keep)))
    validate(rs);done('att',rs)
    cats=dict(zip(['neutrophil','monocyte','eosinophil','basophil','lymphocyte'],['PNN','MO','EO','BA','LY']))
    byname={r['g']:r for r in rs}
    assert len(byname)==len(rs)
    g=defaultdict(list)
    with zipbuf(D/'acevedo-pbc/raw/acevedo_pbc_v1.zip') as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read(outer.namelist()[0]))) as z:
            for f in z.namelist():
                n=Path(f)
                if n.suffix.lower() not in ('.jpg','.jpeg') or n.name.startswith('.') or '__MACOSX' in n.parts:continue
                b=z.read(f);g[sha(b)].append((n.name.lower(),n.parent.name.lower(),b))
    out=[]
    for h,items in g.items():
        if len({a[1] for a in items})>1:continue
        for n,c,b in items:
            if n in byname:
                assert byname[n]['y'].lower()==c
                out.append((b,row(byname[n]['s'],n,cats[c],h=h)));break
    w=Writer('ace',len(out))
    def write(it):
        i,(b,r)=it
        r['px']=w.put(i,decode(b))
        return r
    rs=list(batchmap(write,enumerate(out)))
    assert Counter(r['s'] for r in rs)['test']==3092
    validate(rs);done('ace',rs)

def cyto():
    p=D/'cytologia'
    tr,te=[{a['NAME'] for a in table(p/f'_provenance/split_reference/cytologia_original_{s}.csv')} for s in ('train','test')]
    assert not tr&te
    labels=defaultdict(list)
    for a in table(p/'cytologia_labels.csv'):labels[a['NAME']].append(a)
    assert set(labels)==tr|te
    z=zipbuf(p/'cytologia_images.zip')
    files={Path(n).name:n for n in z.namelist() if Path(n).name in labels}
    singles=[];seen={};bad=set()
    for n,f in files.items():
        b=z.read(f);h=sha(b);s='train' if n in tr else 'test'
        if seen.setdefault(h,s)!=s:bad.add(h)
        for a in labels[n]:singles.append((h,b,s,a))
    assert len(singles)==75437
    unique={};conflict=set()
    for h,b,s,a in singles:
        box=tuple(float(a[k]) for k in ('x1','y1','x2','y2'))
        if h in bad:continue
        if unique.setdefault((h,box),(b,s,a['class']))[2]!=a['class']:conflict.add((h,box))
    keep=[(k,v) for k,v in unique.items() if k not in conflict]
    common={'PNN','BA','MO','EO','LY'}
    w=Writer('cyto',len(keep),False)
    high=store('cyto-518',(sum(a[1][2] in common for a in keep),518,518,3))
    def gen():
        j=0
        for i,((h,box),(b,s,y)) in enumerate(keep):
            hi=j if y in common else -1
            yield i,h,box,b,s,y,hi
            j+=int(y in common)
    def write(t):
        i,h,box,b,s,y,hi=t
        x=crops(decode(b),box)
        if hi>=0:high[hi]=size(x,518)
        return row(s,h,y,hi=hi,px=w.put(i,x))
    rs=list(batchmap(write,gen()))
    validate(rs);done('cyto',rs)
    log('shared classes',Counter(r['s'] for r in rs if r['hi']>=0))

def marrow():
    p=D/'bm_cells49'
    owner={}
    with zipfile.ZipFile(p/'metadata/five_fold_split.xlsx') as z:
        for f in range(5):
            for r in ET.fromstring(z.read(f'xl/worksheets/sheet{2*f+2}.xml')).findall('.//{*}row')[1:]:
                who,kind,name=[''.join(c.itertext()).strip() for c in r]
                owner[Path(name.replace(chr(92),'/')).name]=(who,kind,f)
    d=load(p/'metadata/annotation.json')
    anns=defaultdict(list)
    for a in d['annotations']:anns[a['image_id']].append(a)
    z=zipbuf(p/'raw/BMCELLS49.zip')
    paths={Path(n).name:n for n in z.namelist() if n.lower().endswith('.jpg')}
    entries=[im for im in d['images'] if anns[im['id']]]
    assert len(entries)==2461
    w=Writer('bm',len(entries),mask=True)
    # Full-resolution bytes remain local for view sampling and for extracting MIL members.
    rawdir=BAG/'bm-raw'; rawdir.mkdir(exist_ok=True)
    save(BAG/'bm-categories.json',{str(c['id']):c['name'] for c in d['categories']})
    def make(it):
        i,im=it;n=im['file_name'];g,y,f=owner[n]
        a=z.read(paths[n]);x=decode(a);h,b=x.shape[:2]
        assert (b,h)==(im['width'],im['height'])
        (rawdir/f'{i}.jpg').write_bytes(a)
        mm=np.zeros((h,b),np.uint8)
        boxes=[];polys=[]
        for obj in anns[im['id']]:
            l,t,bw,bh=obj['bbox']
            boxes.append([l/b,t/h,(l+bw)/b,(t+bh)/h,obj['category_id']])
            pp=[np.rint(np.array(v).reshape(-1,2)).astype('int32') for v in obj['segmentation'] if len(v)>=6]
            assert pp
            for v in pp:cv2.fillPoly(mm,[v],1)
            polys.append([v.tolist() for v in pp])
        save(rawdir/f'{i}.json',polys)
        return row('test' if f==0 else 'train',g,y,fold=f,h=sha(a),px=w.put(i,x,mm),box=boxes,wh=[b,h])
    rs=list(batchmap(make,enumerate(entries)))
    assert Counter(a['s'] for a in rs)=={'train':1952,'test':509}
    validate(rs);done('bm',rs)
    counts=Counter(r['g'] for r in rs for _ in r['box'])
    log('BM patients, instances',len(counts),sum(counts.values()))


def extra():
    import itertools
    p=D/'raabin-wbc/data/nucleus_cytoplasm_GT/GroundTruths_bmpformat'
    entries=[(a,p/(part+'_GT_bmp')/a.name) for part in ('Train','Test') for a in sorted((p/(part+'_bmp')).glob('*.bmp'))]
    def read(t):
        a,b=t;m=gray(b.read_bytes())
        if m.ndim==3:m=m[:,:,0]
        if not (m==100).any():return None
        assert set(np.unique(m))<={0,100,255}
        return (a.stem.rsplit('_',1)[0],a.read_bytes(),((m==100)*2+(m==255)).astype('uint8'))
    def package(k,data):
        w=Writer(k,len(data),mask=True)
        def put(it):
            i,(g,b,m)=it
            x=decode(b)
            assert m.shape==x.shape[:2],(m.shape,x.shape)
            return row('test',g,h=sha(b),px=w.put(i,x,m))
        done(k,list(batchmap(put,enumerate(data))))
    ds=[r for r in batchmap(read,entries) if r is not None]
    assert len(ds)==927,len(ds)
    package('raabin',ds)
    z=zipbuf(D/'sslseg/raw/repository.zip')
    for i in (1,2):
        ds=[]
        for f in sorted(z.namelist()):
            if f'/Dataset {i}/' in f and f.endswith('.bmp'):
                m=gray(z.read(f[:-4]+'.png'))
                if m.ndim==3:m=m[:,:,0]
                assert m.max()==255
                ds.append((Path(f).stem,z.read(f),np.select([m==255,m==128,m==0],[2,1,0],default=255).astype('uint8')))
        assert len(ds)==(300 if i==1 else 100)
        package('ssl'+str(i),ds)
    z=zipbuf(D/'krd-wbc/raw/krd_wbc_v2.zip')
    def index(tag):
        return {int(re.sub('[^0-9]','',Path(f).stem)):f for f in z.namelist() if '/'+tag+'/' in f and f.lower().endswith('.jpg') and '__MACOSX' not in f}
    files=index('image');masks=index('mask')
    ds={}
    assert len(files)==len(masks)==600
    for n in sorted(files):
        b=z.read(files[n]);m=gray(z.read(masks[n]))
        if m.ndim==3:m=m[:,:,0]
        ds.setdefault(sha(b),(sha(b),b,(m>=128).astype('uint8')))
    package('krd',list(ds.values()))
    for name,f,exclude in [('allocate','allocate_2026_public_subset/raw/ALLocate_deidentified_dataset.zip',{0}),('univali','univali_2026/raw/dataset-yolo.zip',{0,5,13})]:
        z=zipbuf(D/f)
        files=sorted(k for k in z.namelist() if '/images/' in k and k.lower().endswith(('.jpg','.png')) and not k.startswith('__MACOSX'))
        if name=='univali':files=sorted(np.random.default_rng(SEED).choice(files,500,replace=False))
        w=Writer(name,len(files));rr=[]
        for i,k in enumerate(files):
            label=Path(k.replace('/images/','/labels/')).with_suffix('.txt').as_posix()
            boxes=[]
            for r in z.read(label).splitlines():
                if not r:continue
                c,*v=map(float,r.split())
                if int(c) in exclude:continue
                if len(v)==4:
                    x,y,b,h=v;l=x-b/2;t=y-h/2;right=x+b/2;bottom=y+h/2
                else:
                    l,t=np.min(np.reshape(v,(-1,2)),0);right,bottom=np.max(np.reshape(v,(-1,2)),0)
                boxes.append([l,t,right,bottom,int(c)])
            b=z.read(k)
            rr.append(row('test',sha(b),px=w.put(i,decode(b)),box=boxes))
        log(name,'retained',sum(len(r['box']) for r in rr))
        if name=='allocate':assert len(rr)==20 and sum(len(r['box']) for r in rr)==1372
        done(name,rr)

def camera():
    from src.cls_readout.camera import pair,roster
    p2,b2=roster(2,'test');p1,b1=roster(1,'test');p,tr=roster(2,'train')
    assert not set(tr)&(set(b1)|set(b2))
    def match(n):
        cv2.setRNGSeed(SEED)
        return pair((n,p2/n,p1/n,b2[n],b1[n]))
    pairs=[];ok=0
    for ps,valid in batchmap(match,sorted(b1.keys()&b2.keys()),10):
        pairs.extend(ps);ok+=valid
    log('camera registration',len(pairs),ok,sum(x[0]['paired'] for x in pairs))
    assert len(pairs)==1841
    def read(name):
        b=(p/name).read_bytes()
        return [(b,y,name,box) for y,box in tr[name].values()]
    train=[x for g in batchmap(read,sorted(tr)) for x in g]
    held={sha(r['img']) for ps in pairs for r in ps}
    items=[(b,y,g,box,'train',None,False) for b,y,g,box in train if sha(b) not in held]
    items+=[(r['img'],r['y'],r['group'],r['box'],r['part'],i,r['paired']) for i,ps in enumerate(pairs) for r in ps]
    w=Writer('cam',len(items),False)
    def put(t):
        i,(b,y,g,box,s,j,ok)=t
        return row(s,g,y,pair=j,verified=bool(ok),px=w.put(i,crops(decode(b),box)))
    rs=list(batchmap(put,enumerate(items)))
    assert not {a['px'] for a in rs if a['s']=='train'}&{a['px'] for a in rs if a['s']!='train'}
    done('cam',rs)

def mil():
    from src.cls_readout.data import haemo,hdf
    # Keep the original 241/34/69 slide split. The smaller bag is nested.
    rs=haemo();by=defaultdict(list)
    for i,a in enumerate(rs):by[a['group']].append(i)
    rng=np.random.default_rng(SEED); ids={};j=0
    for g in sorted(by):
        for t,i in enumerate(rng.permutation(by[g])[:256]):
            ids[i]=j if t<64 else -1;j+=int(t<64)
    w=Writer('hm',len(ids),False);hi=store('hm-518',(j,518,518,3))
    out=[]
    for i,r in enumerate(rs):
        if i not in ids:continue
        path,k,ind=r['img']; im=hdf(path)[k][ind]
        x=np.asarray(Image.fromarray(im).convert('RGB'))
        if ids[i]>=0:hi[ids[i]]=size(x,518)
        out.append(row(r['part'],r['group'],r['y'],h=r['md'],hi=ids[i],px=w.put(len(out),x)))
    validate(out);done('hm',out);log('hm-518',j)
    bms=meta('bm')
    def group(y):
        if 'leukemia' in y.lower():return 'leukemia'
        if 'lymphoma' in y.lower():return 'lymphoma'
        if 'aplastic anemia' in y.lower():return 'AA'
        if 'myeloma' in y.lower():return 'MM'
        return {'Myelodysplastic syndrome':'MDS','Non-hematologic disease':'non-hematologic'}.get(y)
    valid=Counter(dict((a['g'],group(a['y'])) for a in bms).values())
    inds=[i for i,a in enumerate(bms) if group(a['y']) and valid[group(a['y'])]>=15]
    w=Writer('bmmil',sum(len(bms[i]['box']) for i in inds))
    def gen():
        n=0
        for i in inds:
            yield i,n
            n+=len(bms[i]['box'])
    def crop(t):
        i,n=t;a=bms[i];x=decode((BAG/f'bm-raw/{i}.jpg').read_bytes());b,h=a['wh']
        return [row(a['fold'],a['g'],group(a['y']),px=w.put(n+k,crops(x,np.rint(np.array(bb[:4])*[b,h,b,h]).astype(int)))) for k,bb in enumerate(a['box'])]
    rr=[r for z in batchmap(crop,gen()) for r in z]
    log('bm rollup',valid);validate(rr);done('bmmil',rr)

def single():
    # Exclude exact source byte and resized pixel matches to any probe inputs.
    ext={v for k in ('att','ace','cyto','bm','krd') for r in meta(k) for v in (r.get('h'),r['px'])}
    rng=np.random.default_rng(SEED);selected=[];skips=Counter()
    def check(b):
        h=sha(b)
        if h in ext:return None
        try:x=decode(b)
        except Exception:return None
        px=sha(size(x).tobytes())
        if px in ext:return None
        ext.update([px,h])
        return x,h,px
    def choose(src,items):
        start=len(selected)
        for b in items:
            if isinstance(b,tuple):
                digest,b=b;assert hashlib.md5(b).hexdigest()==digest
            result=check(b)
            if result is None:skips[src]+=1;continue
            x,h,px=result
            # Keep the exact input pixels for random resized views.
            (BAG/f'cells/{len(selected)}.png').write_bytes(cv2.imencode('.png',x[:,:,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1])[1].tobytes())
            selected.append(row('train',h,src,px=px,h=h))
            if len(selected)-start==10000:break
        assert len(selected)-start==10000
        log(src,'retained',len(selected)-start,dict(skips))
    (BAG/'cells').mkdir(exist_ok=True)
    p=D/'aml-matek/PKG - AML-Cytomorphology_LMU'
    paths=[r.split(maxsplit=1) for r in (p/'AML-Cytomorphology.sums').read_text().splitlines() if r.strip()]
    rng.shuffle(paths)
    def fetch(r):return r[0],(p/r[1]).read_bytes()
    choose('aml',batchmap(fetch,paths[:10300],14))
    def bmc():
        files=sorted((D/'bmc/raw/huggingface/data').glob('train-*.parquet'))
        ix=[]
        for f in files:
            z=pq.ParquetFile(f);ix.extend([(f,i) for i in range(z.num_row_groups)])
        rng.shuffle(ix)
        for f,i in ix:
            a=pq.ParquetFile(f).read_row_group(i,columns=['image']).to_pylist()
            rng.shuffle(a)
            for x in a:yield x['image']['bytes']
    choose('bmc',bmc())
    done('single',selected)


def packcells():
    # Packed stream of losslessly decoded RGB inputs. Keep original variable sizes.
    def pack(name,src):
        offset=0;index=[]
        with (BAG/(name+'.bin')).open('wb',buffering=16*1024**2) as out:
            for xs in src:
                for x in xs:
                    h,w,d=x.shape
                    assert d==3
                    index.append([offset,h,w])
                    out.write(x.tobytes())
                    offset+=x.size
        save(BAG/(name+'-index.json'),index)
        log(name,len(index),offset)
    pack('singles',( [x] for x in batchmap(lambda i:decode((BAG/f'cells/{i}.png').read_bytes()),range(20000),12)))

def packmarrow():
    rs=meta('bm');train=[i for i,a in enumerate(rs) if a['s']=='train']
    cfg=load(ROOT/'configs/t038/run.json')['ssl']
    tr=sorted(train)
    val0,sat0=cfg['value_min'],cfg['saturation_max']
    rng=np.random.default_rng(42);n=cfg['batch']*cfg['updates']
    initial=sorted(rng.choice(tr,100,False))
    # Drop before cropping and never use hidden geometry to construct or tune the ignore region.
    keep={};audit={}
    def raw(i):return decode((BAG/f'bm-raw/{i}.jpg').read_bytes())
    for i in tr:
        count=len(rs[i]['box'])
        keep[i]=sorted(rng.choice(count,(count+int(rng.integers(2)))//2,False).tolist())
    def target(i,x):
        out=np.zeros(x.shape[:2],'uint8')
        objects=load(BAG/f'bm-raw/{i}.json')
        for a in keep[i]:
            for pp in objects[a]:cv2.fillPoly(out,[np.asarray(pp,np.int32)],1)
        return out
    def ignore(x,mm):
        c=cv2.cvtColor(x,cv2.COLOR_RGB2HSV)
        return ((c[:,:,2]<val0)|(c[:,:,1]>sat0))&(mm==0)
    def inspect(i):
        x=raw(i);mm=target(i,x)
        mask=ignore(x,mm)
        v=cv2.cvtColor(x,cv2.COLOR_RGB2HSV)
        # Descriptive colour bins only. No true-negative labels are assigned using hue.
        pink=((v[:,:,0]<12)|(v[:,:,0]>=158))&(v[:,:,1]>32)&(mm==0)
        purple=(v[:,:,0]>112)&(v[:,:,0]<158)&(v[:,:,2]<185)&(mm==0)
        counts=[int(v.sum()) for v in [mask,mm==0,pink,pink&mask,purple,purple&mask]]
        vis=np.stack([mask*230,mm*230,np.zeros_like(mm)],-1).astype('uint8')
        return counts,np.hstack([size(x,280)[:,:,::-1],size(vis,280,True)])
    def audit_input():
        result=list(batchmap(inspect,initial,6))
        counts=np.array([a for a,b in result])
        ratio=counts[:,0]/counts[:,1]
        order=np.argsort(ratio)
        ix=order[[0,9,24,49,74,89,99]]
        cv2.imwrite(str(P/'train-mask-audit.jpg'),np.vstack([result[i][1] for i in ix]))
        np.save(P/'train-mask-coverage.npy',counts)
        return counts.sum(0)
    totals=audit_input();original=totals[0]/totals[1]
    if original<.1 or original>.9:
        # One recalibration, on visible unlabelled pixel scores only.
        values=[]
        for i in initial:
            x=raw(i);mm=target(i,x);v=cv2.cvtColor(x,cv2.COLOR_RGB2HSV).astype('int16')
            values.append(np.maximum(200-v[:,:,2],v[:,:,1]-50)[mm==0][::100])
        delta=int(np.median(np.concatenate(values)))
        val0-=delta;sat0+=delta
        totals=audit_input()
    audit=dict(training_views=len(initial),initial_ratio=original,value_min=val0,saturation_max=sat0,coverage=totals[0]/totals[1],pink_bin_fraction=totals[3]/max(1,totals[2]),purple_bin_fraction=totals[5]/max(1,totals[4]),visible_instances=sum(map(len,keep.values())),all_instances=sum(len(rs[i]['box']) for i in tr))
    log('visible-only precheck',audit)
    save(BAG/'ignore.json',audit)
    # Contiguous tiles by mother field, randomized at training time.
    freq=np.bincount(rng.choice(tr,n),minlength=len(rs))
    def make(i):
        x=raw(i);mm=target(i,x);h,w=mm.shape
        mask=mm.copy();mask[ignore(x,mm)]=255
        cells=[crops(x,np.rint(np.array(bb[:4])*[w,h,w,h]).astype(int)).copy() for bb in rs[i]['box']]
        rng=np.random.default_rng(42000+i)
        loc=[(int(rng.integers(h-223)),int(rng.integers(w-223))) for _ in range(freq[i])]
        tiles=np.stack([x[y:y+224,l:l+224] for y,l in loc])
        truth=np.stack([mask[y:y+224,l:l+224] for y,l in loc])
        return cells,tiles,truth,loc
    index=[];offset=0;locs=[];empty=0
    def chunks():
        for start in range(0,len(tr),40):
            for i,item in zip(tr[start:start+40],batchmap(make,tr[start:start+40],8)):yield i,item
    with (BAG/'bmcell.bin').open('wb',buffering=2**24) as f,(BAG/'tiles.bin').open('wb',buffering=2**24) as f2,(BAG/'fg.bin').open('wb',buffering=2**24) as f3:
        for i,(cells,tiles,masks,loc) in chunks():
            for x in cells:
                h,w=x.shape[:2];index.append([offset,h,w])
                f.write(x.tobytes());offset+=x.size
            f2.write(tiles.tobytes());f3.write(masks.tobytes())
            empty+=int((~(masks==1).any((1,2))).sum())
            locs.extend([(i,y,x) for y,x in loc])
    assert len(index)==21778 and len(locs)==n
    save(BAG/'bmcell-index.json',index);save(BAG/'tile-index.json',locs);save(BAG/'keep.json',keep)
    log('training',len(index),'crops',len(locs),'tiles, without visible positive',empty)
    audit.update(no_visible_tiles=empty,tiles=len(locs),centres_sha=sha(json.dumps(locs).encode()),keep_sha=sha(json.dumps(keep).encode()))
    save(BAG/'ignore.json',audit)

