"""Within-view registration follows the active src/cls_readout/camera.py with no inference dependencies."""
from .common import *
def roster(camera,part):
    p=D/f'leukemiaattri/raw/H_100X_C{camera}'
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
        pairs.append([(img,bb[k][0],cam,name,bb[k][1],k in good,k) for img,bb,cam in [(r2,b2,'C2'),(r1,b1,'C1')]])
    return pairs,int(h is not None)

def camera():
    p1,b1=roster(1,'test');p2,b2=roster(2,'test')
    def match(n):
        cv2.setRNGSeed(42)
        return pair((n,p2/n,p1/n,b2[n],b1[n]))
    def gen():
        for pairs,ok in parallel(match,sorted(set(b1)&set(b2)),12,32):
            for items in pairs:
                if not items[0][5]:continue
                for img,y,s,n,box,valid,cell in items:
                    yield record(f'{s}/{n}/{cell}',n,y,s,crop=box,pair=key('pair',n,cell)),img
    count=inventory('camera',gen(),6,24)
    assert count==3582,count
    return count

ATTR=['cell_size','nuclear_chromatio','nuclear_shape','nucleolus','cytoplasm','cytoplasmic_basophilia','cytoplasmic_vacuoles']
def labels(d,s):
    if (d/'labels.zip').exists():
        with zipfile.ZipFile(d/'labels.zip') as z:return json.loads(z.read(f'json_labels/{s}.json'))
    return load(d/'json_labels'/f'{s}.json')
def leuk():
    dirs=sorted((D/'leukemiaattri/raw').glob('[HL]*'))
    excluded={x['file_name'] for d in dirs for s in (['train','test'] if d.name.startswith('H_100X') else ['test']) for x in labels(d,s)['images']}
    groups=defaultdict(list)
    for d in dirs:
        if d.name.startswith('H_100X'):continue
        folder=next(p for p in d.iterdir() if p.name.lower()=='images')
        tr=next(f for f in folder.iterdir() if f.name.lower()=='train')
        t=labels(d,'train');ids={x['id']:x for x in t['images']}
        for i,a in enumerate(t['annotations']):
            im=ids[a['image_id']];n=im['file_name'];x,y,w,h=a['bbox']
            if n in excluded or a['category_id']==14 or min(w,h)<=0:continue
            if x<0 or y<0 or x+w>im['width'] or y+h>im['height']:continue
            groups[n].append((key('leuk','object',d.name,n,i),record(f'{d.name}/{n}/{i}',n,a['category_name'],crop=[x,y,x+w,y+h],attrs=[int(a[k]) for k in ATTR]),tr/n))
    assert len(groups)==6371,len(groups)
    return inventory('leuk',(min(groups[g],key=lambda r:r[0])[1:] for g in sorted(groups)),14,48)
