"""Freeze parents and an index-addressed RGB cache shared by the five runs."""
from data import rows,record,root,out
from pathlib import Path
import numpy as np,cv2,pandas as pd,json,zipfile,subprocess,tempfile,sys
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
import pyarrow.parquet as pq
from functools import lru_cache
rng=np.random.default_rng(20261218)
@lru_cache(None)
def folder(d):
    return next(p.parent for p in Path('runs/R001').glob('E*/*/'+d+'.ok')
                if p.parent.name.endswith(('shared','rgb','others','parquet','fix')) and (d!='AML' or p.parent.name.endswith('shared')))
def old(d):
    return json.loads((folder(d)/(d+'.json')).read_text())
def sample(records,n,rare=0):
    if n==len(records):return records
    bins=defaultdict(list)
    for r in records:bins[r['label']].append(r)
    ans=[r for k,b in bins.items() if len(b)<=rare for r in b]
    large=[b for b in bins.values() if len(b)>rare]
    remaining=sum(map(len,large))
    for b in large:
        size=round(len(b)*(n-len(ans))/remaining)
        ans.extend(rng.choice(b,size,replace=False))
        remaining-=len(b)
    assert len(ans)==n
    return ans
def manifest():
    deny=set()
    chosen=[]
    iso=json.loads(next(Path('runs/R001/E4').glob('*embeddings/BMC_isolated.json')).read_text())
    for d,n in dict(BMC=38000,MLL=14000,AML=10000,Ra=10172,Nu=1213,D1=210,KRD=420,
                    WB=0,Ace8=0,KU=0,D2=0,RG=0,HR=0,Bench=0,MDS=0,BBBC=0,Cyto=0,BM49=0).items():
        allrows=old(d)
        deny.update(r['parent'] for r in allrows if r['split']!='train')
        if d=='D2':
            idx=[i for i,r in enumerate(allrows) if r['split']=='train']
            assert len(set(allrows[i]['parent'] for i in idx))==len(idx)==70
            dev=np.random.default_rng(21).choice(idx,21,replace=False)
            np.save(out/'D2_dev.npy',dev)
            deny.update(allrows[i]['parent'] for i in dev)
        if not n:continue
        use=[dict(r,row=i,source=d) for i,r in enumerate(allrows) if r['split']=='train'
            and not (d=='BMC' and r['id'] in iso)]
        if d=='BMC':assert len(use)==137089
        if d=='Ra':assert not {'1148','2141','2127'} & {r['id'] for r in use}
        chosen+=sorted(sample(use,n,500 if d=='BMC' else 0),key=lambda r:r['row'])
        print(d,len(use),n)
    for d,n in [('aml-hehr',22000),('warty-pig',278),('bccd',205),('lisc',180),('aslan-bcdd',100),('raabin-leukemia',3245)]:
        rs=rows(d)
        if d=='aml-hehr':
            patients=sorted({r[2].split('/')[2] for r in rs})
            assert len(patients)==189
            train=set(rng.choice(patients,151,replace=False))
            (out/'patients.json').write_text(json.dumps(sorted(train)))
            rs=[r for r in rs if r[2].split('/')[2] in train and r[0] not in ('13415','18728')]
        if d in ['bccd','lisc']:
            deny.update(r[7] for r in rs if r[3]!='train')
            rs=[r for r in rs if r[3]=='train']
        use=[dict(record(r),source=d,row=-1,split='train') for r in {r[7]:r for r in rs}.values()]
        chosen+=sample(use,n)
        print(d,len(use),n)
    df=pd.DataFrame(chosen)[['source','row','id','parent','split','label','archive','file']]
    assert len(df)==100023 and not set(df.parent)&deny
    print('parents',df.parent.nunique(),'held out',len(deny),df.groupby('source').size())
    df.to_parquet(out/'train_pool_100k.parquet',index=False)
    np.save(out/'trace.npy',np.concatenate([rng.permutation(len(df)) for _ in range(11)])[:1024000].astype('int32'))
    return df
@lru_cache(None)
def old_pixels(d):return np.load(folder(d)/(d+'.npy'),'r')
def block(job):
    d,group=job
    target=np.load(out/'images.npy','r+')
    def put(i,img):
        assert img is not None,(d,i)
        target[i]=cv2.resize(img,(224,224),interpolation=cv2.INTER_AREA if len(img)>224 else cv2.INTER_CUBIC)
    def decode(i,b):
        x=cv2.imdecode(np.frombuffer(b,np.uint8),cv2.IMREAD_COLOR)
        assert x is not None,(d,i)
        put(i,x[:,:,::-1])
    if group[0][1]>=0:
        src=old_pixels(d)
        if src.shape[1]==224:
            target[[e[0] for e in group]]=src[[e[1] for e in group]]
        else:
            for i,j,*_ in group:put(i,src[j])
    elif d=='aml-hehr':
        for i,j,a,f in group:decode(i,(root/d/f).read_bytes())
    elif d=='warty-pig':
        m={int(f):i for i,j,a,f in group}
        for k,r in enumerate(pq.read_table(root/group[0][2],columns=['image'])['image']):
            if k in m:decode(m.pop(k),r.as_py()['bytes'])
        assert not m
    else:
        a=group[0][2]
        p=(root/d/'data/LeukemiaData'/group[0][3].split('!')[0] if d=='raabin-leukemia' else root/a)
        pairs=[(i,f.split('!')[-1]) for i,j,a,f in group]
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                for i,f in pairs:decode(i,z.read(f))
        else:
            with tempfile.TemporaryDirectory(dir='/tmp') as t:
                subprocess.run(['bsdtar','-xf',str(p),'-C',t,'--',*[f for i,f in pairs]],check=True)
                for i,f in pairs:decode(i,(Path(t)/f).read_bytes())
    return d,len(group)
if __name__=='__main__':
    df=manifest()
    np.lib.format.open_memmap(out/'images.npy','w+',dtype='uint8',shape=(len(df),224,224,3))
    jobs=defaultdict(list)
    for i,r in df.iterrows():
        key=r.file.split('!')[0] if r.source=='raabin-leukemia' else r.archive if r.row<0 and r.source!='aml-hehr' else i//384
        jobs[r.source,key].append((i,r.row,r.archive,r.file))
    order=list(jobs.items())
    rng.shuffle(order)
    with ProcessPoolExecutor(32) as pp:
        futs=[pp.submit(block,(d,group)) for (d,k),group in order]
        count=Counter()
        for j,f in enumerate(as_completed(futs)):
            d,n=f.result()
            count[d]+=n
            if j%20==0:print(sum(count.values()),count)
    assert count==Counter(df.source)
    (out/'ready').touch()
