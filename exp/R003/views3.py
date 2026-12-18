import numpy as np,torch,cv2,math
from torchvision.transforms._functional_tensor import _rgb2hsv,_hsv2rgb
from torch.nn import functional as F
cv2.setNumThreads(1)

def geometry(im,r):
    for _ in range(10):
        area=r.uniform(.32,1)*224**2
        ratio=math.exp(r.uniform(-.28768207245,.28768207245))
        w=round(math.sqrt(area*ratio))
        h=round(math.sqrt(area/ratio))
        if max(w,h)<=224:break
    else:w=h=224
    i,j=r.integers([225-h,225-w])
    z=cv2.resize(im[i:i+h,j:j+w],(224,224),interpolation=cv2.INTER_CUBIC)
    flips=r.random(3)<.5
    return transform(z,flips), (i,j,h,w,*flips)

def transform(z,flips):
    if flips[0]:z=z[:,::-1]
    if flips[1]:z=z[::-1]
    if flips[2]:z=np.rot90(z)
    return z

def overlap(geom):
    a=np.array(geom,dtype=int)
    b=np.roll(a,64,axis=0)
    start=np.maximum(a[:,:2],b[:,:2])
    stop=np.minimum(a[:,:2]+a[:,2:4],b[:,:2]+b[:,2:4])
    edges=16*a[:,:2,None]+a[:,2:4,None]*np.arange(17)
    valid=(edges[:,:,:-1]>=16*start[:,:,None])&(edges[:,:,1:]<=16*stop[:,:,None])
    maps=valid[:,0,:,None]&valid[:,1,None,:]
    return np.stack([transform(m,g[4:]) for m,g in zip(maps,geom)]).reshape(128,256)

def blocks(r):
    a=np.zeros((128,16,16),bool)
    select=r.permutation(128)[:64]
    for j,i in enumerate(select):
        total=round(256*(.1+.4*(j+r.random())/64))
        mask=a[i]
        for _ in range(24):
            left=total-mask.sum()
            if left<4:break
            area=r.uniform(4,max(4,left))
            ratio=math.exp(r.uniform(-1.2,1.2))
            h,w=[min(15,round(math.sqrt(q))) for q in (area*ratio,area/ratio)]
            y,x=r.integers([17-h,17-w])
            v=mask[y:y+h,x:x+w]
            if v.size-v.sum()<=left:v[:]=True
        left=total-mask.sum()
        if left:mask.flat[r.choice(np.flatnonzero(~mask),left,replace=False)]=True
    return a.reshape(128,-1)

class Stream(torch.utils.data.Dataset):
    def __init__(self,pool,steps):
        self.images=np.load(pool/'images.npy','r')
        self.trace=np.load(pool/'trace.npy').reshape(-1,64)
        self.steps=steps
    def __len__(self):return self.steps*4
    def __getitem__(self,i):
        r=np.random.default_rng(20261218+i)
        ix=np.tile(self.trace[i],2)
        images,geom=zip(*(geometry(self.images[j],r) for j in ix))
        original=np.stack(images)
        return original,overlap(geom),blocks(r),i

def augment(batch):
    img,region,mask,i=batch
    raw=img.cuda(non_blocking=True).permute(0,3,1,2)/255
    r=np.random.default_rng(111+i)
    x=raw.clone()
    p=r.random((128,9))
    amp=[.4,.4,.2,.1]
    f=x.new_tensor((2*p[:,:4]-1)*amp+[1,1,1,0])
    order=p[:,4:8].argsort(1)
    coeff=x.new_tensor([.2989,.587,.114])[None,:,None,None]
    for k in range(4):
        for op in range(4):
            j=np.flatnonzero((order[:,k]==op)&(p[:,8]<.8))
            if not len(j):continue
            z=x[j]
            t=f[j,op,None,None,None]
            if op==0:z=z*t
            if op==1:z=z*t+(1-t)*(z*coeff).sum(1,keepdim=True).mean((2,3),keepdim=True)
            if op==2:z=z*t+(1-t)*(z*coeff).sum(1,keepdim=True)
            if op==3:
                a=_rgb2hsv(z)
                a[:,0]=(a[:,0]+t[:,0])%1
                z=_hsv2rgb(a)
            x[j]=z.clamp(0,1)
    gray=x.new_tensor(r.random(128)<.2,dtype=torch.bool)
    x=torch.where(gray[:,None,None,None],(x*coeff).sum(1,keepdim=True),x)
    blur=np.random.default_rng(712+i)
    sigma=x.new_tensor(blur.uniform(.1,2,128))
    sigma[64:]*=x.new_tensor(blur.random(64)<.1)
    g=torch.arange(-6,7,device='cuda')/sigma[:,None].clamp_min(.01)
    filt=(-.5*g.square()).softmax(1).repeat_interleave(3,0)[:,None,None,:]
    xx=F.pad(x.reshape(1,384,224,224),(6,6,6,6),mode='reflect')
    x=F.conv2d(F.conv2d(xx,filt,groups=384),filt.mT,groups=384).view_as(x)
    sol=x.new_tensor(r.random(64)<.2,dtype=torch.bool)[:,None,None,None]
    x[64:]=torch.where(sol&(x[64:]>=.5),1-x[64:],x[64:])
    mean=x.new_tensor([.485,.456,.406])[None,:,None,None]
    std=x.new_tensor([.229,.224,.225])[None,:,None,None]
    student=(x-mean)/std
    return student,region.cuda(non_blocking=True),mask.cuda(non_blocking=True)
