"""Fixed, paired perturbations. All random parameters keyed to parent index."""
from stains import *
from torchvision.transforms import functional as TF
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
import cv2
cv2.setNumThreads(1)
targets=['D1','Raabin','AML']
levels=[.85,.7,.55,.4,1.15,1.3,1.5,1.8]
views=['clean','recon']+[f'{d}_{i/5}' for d in targets for i in range(1,6)]+[f'{axis}_{s}' for axis in ['all','blue','eosin','azure'] for s in levels]+[f'jitter_{s}' for s in [.25,.5,1.,1.5,2.]]+['gray','solar']
def paired_lab(a,b):
    # Exact discrete W2 between paired, equal-mass samples of 64 pixels per cell.
    v=np.stack([a,b]).reshape(2,-1,3)
    idx=np.random.default_rng(2026).choice(v.shape[1],64,replace=False)
    lab=cv2.cvtColor(v[:,idx].astype(np.float32)/255,cv2.COLOR_RGB2LAB)
    cost=cdist(*lab,metric='sqeuclidean')
    return np.sqrt(cost[linear_sum_assignment(cost)].mean())

def jitter(x,ids,scale,amps=(.4,.4,.2,.1)):
    # Generate a separate order and direction per image, identical at every scale.
    params=np.array([np.random.default_rng(1729+int(i)).random(8) for i in ids])
    order=params[:,4:].argsort(1)
    fac=(params[:,:4]*2-1)*np.asarray(amps)*scale+[1,1,1,0]
    z=x.permute(0,3,1,2).float()/255
    for j in range(4):
        for op in range(4):
            ix=np.where(order[:,j]==op)[0]
            if not len(ix):continue
            u=z[ix]
            t=z.new_tensor(fac[ix,op])[:,None,None,None]
            if op==0:y=u*t
            if op==1:y=u*t+(1-t)*TF.rgb_to_grayscale(u).mean((2,3),keepdim=True)
            if op==2:y=u*t+(1-t)*TF.rgb_to_grayscale(u)
            if op==3:
                from torchvision.transforms._functional_tensor import _rgb2hsv,_hsv2rgb
                hsv=_rgb2hsv(u);hsv[:,0]=(hsv[:,0]+t[:,0])%1
                y=_hsv2rgb(hsv)
            z[ix]=y.clamp(0,1)
    return (z.permute(0,2,3,1)*255).round().byte()

def apply(x,ids,view,w,h,templates):
    if view=='clean':return x
    if view=='gray':return TF.rgb_to_grayscale(x.permute(0,3,1,2),3).permute(0,2,3,1)
    if view=='solar':return torch.where(x>=128,255-x,x)
    if view!='recon':
        a,s=view.split('_');s=float(s)
        if a=='jitter':return jitter(x,ids,s)
        if a in templates:w=unit((1-s)*w+s*templates[a])
        elif a=='all':h=h*s
        else:
            f=h.new_ones(3);f[['blue','eosin','azure'].index(a)]=s
            h=h*f
    return synth(w,h,x.shape[1])

if __name__=='__main__':
    for d in ('Ace','KU','WB','RG'):
        x=torch.as_tensor(np.load(rgb/(d+'.npy'),mmap_mode='r')[:3].copy(),device='cuda')
        w,h=fit(x)
        a={t:ref(w) for t in targets}
        for v in views:
            y=apply(x,np.arange(len(x)),v,w,h,a)
            assert x.shape==y.shape and y.dtype==torch.uint8
            if v=='clean':assert paired_lab(x[0].cpu().numpy(),y[0].cpu().numpy())==0
        assert torch.equal(jitter(x,[0,1,2],1),jitter(x,[0,1,2],1))
        print(d,len(views),'views OK')
