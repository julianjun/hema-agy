"""T041. Immutable public inputs, private sample records and public aggregates."""
import os, json, csv, time, hashlib, io, zipfile, itertools
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import cv2
from PIL import Image
os.umask(0o077)
cv2.setNumThreads(1)
ROOT=Path(os.environ['RH_PROJECT'])
OUT=Path(os.environ['RH_EXP_DIR'])
P=ROOT/'scratch/t041'
D=Path('/public/home/jjhe/dataset')
def load(path):
    with open(path) as f:return json.load(f)
C=load(ROOT/'configs/t041/run.json')
def save(path,obj):
    path=Path(path);tmp=path.with_name(path.name+f'.{os.getpid()}.tmp')
    with tmp.open('w') as f:json.dump(obj,f,ensure_ascii=False,allow_nan=False,default=lambda v:v.tolist(),separators=(',',':'))
    tmp.replace(path)
def log(*a):print(time.strftime('%F %T'),*a,flush=True)
def table(path):
    with open(path,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(path,rows):
    if not rows:return
    with open(path,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def sha(b):return hashlib.sha256(b).hexdigest()
def key(*parts):return sha('|'.join(map(str,(42,)+parts)).encode())
def zipbuf(path):return zipfile.ZipFile(io.BytesIO(path.read_bytes()))
def decode(b):
    im=cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None:return np.asarray(Image.open(io.BytesIO(b)).convert('RGB'))
    return cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
def encode(x):
    return cv2.imencode('.png',x[:,:,::-1] if x.ndim==3 else x,[cv2.IMWRITE_PNG_COMPRESSION,1])[1].tobytes()
def resize(x,side=224,mask=False):
    return cv2.resize(x,(side,side),interpolation=cv2.INTER_NEAREST if mask else cv2.INTER_LINEAR)
def crop(x,b):
    l,t,r,d=b
    return x[max(0,int(t)):min(len(x),int(np.ceil(d))),max(0,int(l)):min(x.shape[1],int(np.ceil(r)))]
def parallel(fn,it,workers=10,block=128):
    it=iter(it)
    with ThreadPoolExecutor(workers) as pool:
        while b:=list(itertools.islice(it,block)):yield from pool.map(fn,b)
def fingerprint(x):
    thumb=cv2.resize(cv2.cvtColor(x,cv2.COLOR_RGB2GRAY),(32,32),interpolation=cv2.INTER_AREA)
    a=cv2.dct(thumb.astype('f'))[:8,:8].ravel()
    ph=int.from_bytes(np.packbits(a>np.median(a[1:])).tobytes(),'little')
    return ph,thumb.tobytes()
def record(n,g,y='',s='pool',**kw):
    return dict(n=str(n),g=str(g),y=str(y),s=s,**kw)
def inventory(name,items,workers=10,block=128):
    meta=P/(name+'.json')
    if meta.exists():log('reuse',name);return len(load(meta))
    def process(item):
        r,b=item
        if isinstance(b,Path):b=b.read_bytes()
        md5=hashlib.md5(b).hexdigest()
        if 'md5' in r:assert r['md5']==md5
        img=decode(b)
        if 'crop' in r:img=crop(img,r['crop'])
        assert img.size
        ph,thumb=fingerprint(img)
        r.update(md5=md5,h=sha(b),px=sha(img.tobytes()),ph=ph,w=img.shape[1],height=img.shape[0])
        if 'crop' in r or len(b)>max(img.size,300000):b=encode(img)
        return r,b,thumb
    rs=[]
    with (P/(name+'.pack')).open('wb',buffering=8<<20) as fp,(P/(name+'.thumb')).open('wb') as th:
        for r,b,t in parallel(process,items,workers,block):
            r['addr']=[fp.tell(),len(b)];fp.write(b);th.write(t);rs.append(r)
            if len(rs)%10000==0:log(name,len(rs))
    assert len(rs)>0
    save(meta,rs);log('ready',name,len(rs),Counter(a['s']for a in rs));return len(rs)
def raw(pack,r):
    pos,size=r['addr']
    return decode(pack[pos:pos+size])
