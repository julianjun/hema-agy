"""Within-view transfer. Published C2 labels are expert annotations. C1 uses propagated labels."""
from collections import defaultdict,Counter
import json,hashlib
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from . import data
from .extract import extract
from .classify import linear
from .model import CFG
import torch

def roster(camera,part):
    p=data.B/f'leukemiaattri/raw/H_100X_C{camera}'
    doc=json.loads((p/f'json_labels/{part}.json').read_text())
    views={a['id']:a['file_name'] for a in doc['images']}
    out=defaultdict(dict)
    for a in doc['annotations']:
        if a['category_id']==14:continue
        x,y,w,h=a['bbox']
        if w<=0 or h<=0:continue
        n=views[a['image_id']]
        out[n][a['cell_id']]=(a['category_name'],(x,y,x+w,y+h))
    return p/'Images'/part,out

def register(im2,im1):
    s=cv2.SIFT_create(nfeatures=650)
    kp1,d1=s.detectAndCompute(im1,None)
    if d1 is None or len(kp1)<8:return
    for flip in [False,True]:
        kp2,d2=s.detectAndCompute(im2[:,::-1].copy() if flip else im2,None)
        if d2 is None or len(kp2)<8:continue
        m=[a for a,b in cv2.BFMatcher().knnMatch(d2,d1,k=2) if a.distance<.75*b.distance]
        if len(m)<8:continue
        u=np.float32([kp2[a.queryIdx].pt for a in m])
        v=np.float32([kp1[a.trainIdx].pt for a in m])
        if flip:u[:,0]=im2.shape[1]-1-u[:,0]
        h,mask=cv2.findHomography(u,v,cv2.RANSAC,4.)
        if h is None or mask.sum()<8 or mask.mean()<.4:continue
        if cv2.contourArea(cv2.convexHull(u[mask.ravel()>0]))<.015*im2.size:continue
        if np.isfinite(h).all():return h
def pair(item):
    name,path2,path1,b2,b1=item
    r2,r1=path2.read_bytes(),path1.read_bytes()
    im2,im1=[cv2.imdecode(np.frombuffer(v,np.uint8),cv2.IMREAD_GRAYSCALE) for v in (r2,r1)]
    if im2 is None or im1 is None:return [],0
    h=register(im2,im1)
    keys=sorted(k for k in b1.keys()&b2.keys() if b1[k][0]==b2[k][0])
    if not keys:return [],0
    good=set()
    if h is not None:
        xy=lambda b:np.float32([[(v[1][0]+v[1][2])/2,(v[1][1]+v[1][3])/2] for v in b.values()])
        a=cv2.perspectiveTransform(xy(b2)[None],h)[0]
        z=xy(b1)
        dist=np.linalg.norm(a[:,None]-z[None,:],axis=-1)
        for k in keys:
            i,j=list(b2).index(k),list(b1).index(k)
            x,y,r,b=b1[k][1]
            if dist[i].argmin()==j and dist[:,j].argmin()==i and dist[i,j]<.35*min(r-x,b-y):
                good.add(k)
    pairs=[]
    for k in keys:
        pairs.append([data.row(img,bb[k][0],cam,name,bb[k][1],paired=k in good,cell=k) for img,bb,cam in [(r2,b2,'C2'),(r1,b1,'C1')]])
    return pairs,int(h is not None)

def run(net,rep,job):
    cv2.setNumThreads(1)
    p2,b2=roster(2,'test')
    p1,b1=roster(1,'test')
    p,tr=roster(2,'train')
    assert not set(tr)&(set(b1)|set(b2))
    def read(name):
        img=(p/name).read_bytes()
        return [data.row(img,y,'dev',name,box) for y,box in tr[name].values()]
    with ThreadPoolExecutor(10) as pool:
        train=[x for group in pool.map(read,sorted(tr)) for x in group]
        targets=[]
        successes=0
        for pairs,ok in pool.map(pair,[(n,p2/n,p1/n,b2[n],b1[n]) for n in sorted(set(b1)&set(b2))]):
            successes+=ok
            targets.extend(pairs)
    held={i['md'] for t in targets for i in t}
    train=data.split(data.dedup([r for r in train if r['md'] not in held]),True)
    print('camera registered views',successes,'matched pairs',sum(t[0]['paired'] for t in targets),len(targets),flush=True)
    rs,x=extract(net,'camera',train+[i for t in targets for i in t])
    lookup={(a['group'],a['cell'],a['part']):i for i,a in enumerate(rs) if a['part'].startswith('C')}
    pairs=[(i,lookup[(n,k,'C1')]) for (n,k,c),i in lookup.items() if c=='C2' and (n,k,'C1') in lookup]
    labels,y=np.unique([a['y'] for a in rs],return_inverse=True)
    parts=np.array([r['part'] for r in rs])
    yt=torch.tensor(y,device='cuda')
    masks=[torch.tensor(parts==s,device='cuda') for s in ['train','val']]
    assert len(set(y[parts=='train']))==len(labels)
    probs={}
    for key in ('cls','patch'):
        probs[key],fit=linear(x[key].cuda().float(),yt,*masks,len(labels))
        rep.tables['fits'].append(dict(task='camera',method=key,**fit))
    for unit,arr in [('camera',[ij for ij in pairs if rs[ij[0]]['paired']]),('view',pairs)]:
        rep.log(unit,registered_views=successes,common_candidates=len(targets),usable_pairs=len(arr),eligible_views=len({rs[t[0]]['group'] for t in arr}))
        if not arr or len(np.unique(y[np.array(arr)[:,0]]))<2:continue
        for cam,ix in zip(['C2','C1'],np.array(arr).T):
            cases=[rs[i] for i in ix]
            rep.record(unit+'_'+cam,cases,labels,y[ix],{k:v[ix] for k,v in probs.items()},[('patch','cls')])
        # Identical view ordering and truth in both calls produce the same bootstrap draws.
        assert np.all(y[np.array(arr)[:,0]]==y[np.array(arr)[:,1]])
        rep.combine(unit+'_shift',[(unit+'_'+s,'patch - cls') for s in ('C1','C2')],[1,-1])
