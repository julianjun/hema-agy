from common import *
from concurrent.futures import ProcessPoolExecutor
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from itertools import combinations
from views import TF
from measure import table
low=[d.replace('100X','40X') for d in devices]
pool=six+devices+low+segA
def assigned(d):
    if d in six:return [i for i in six if i!=d]
    if d in devices:return [i for i in devices if i!=d]+[d.replace('100X','40X')]
    if d in low:return [d.replace('40X','100X')]
    return [i for i in segA if i!=d]
def basispath():
    return next(R.glob('E1/*-templates/distance.csv')).parent
@lru_cache(32)
def basis(d):
    return dict(np.load(basispath()/f'{d}.npz'))
def estimate(arg):
    gpu,ds=arg
    torch.cuda.set_device(gpu)
    for d in ds:
        idx=fiveids(d,'train')
        a=prototype(d,idx)
        # Deterministic reservoir from each training image before pooled sampling.
        rng=np.random.default_rng(120)
        pixels=[]
        for b in batches(idx,128):
            x=imgs(d)[b].reshape(len(b),-1,3)
            pixels.append(x[:,rng.choice(x.shape[1],48,replace=False)])
        raw=np.concatenate(pixels).reshape(-1,3)
        lab=cv2.cvtColor(raw.reshape(-1,1,3).astype('float32')/255,cv2.COLOR_RGB2LAB).reshape(-1,3)
        for k,values in [('full',lab),('nonwhite',lab[~(raw==255).all(1)])]:
            a[k]=values[rng.choice(len(values),1024,replace=False)]
        np.savez(out/f'{d}.npz',**a)
        print(d,len(idx),'reference',a['w'].round(3).tolist())
def distances():
    rows=[]
    for d in pool:
        a=np.load(out/f'{d}.npz')
        for t in assigned(d):
            b=np.load(out/f'{t}.npz')
            r=dict(source=d,target=t,angle=np.degrees(np.arccos((a['w']*b['w']).sum(1).clip(-1,1))).mean(),
                   p99=np.linalg.norm(a['q']-b['q']))
            for k in ['full','nonwhite']:
                c=cdist(a[k],b[k],'sqeuclidean')
                r[k]=np.sqrt(c[linear_sum_assignment(c)].mean())
            rows.append(r)
    table(out/'distance.csv',rows)
    grid(out/'samples.png',[[(imgs(d)[i],d+' '+str(i)) for i in fiveids(d,'train')[:4]] for d in pool])
def lab_align(x,tmp):
    # CIELAB D65, per-image source moments, fixed target training moments.
    a=x.float()/255
    a=torch.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
    mat=a.new_tensor([[.4124564,.3575761,.1804375],[.2126729,.7151522,.072175],[.0193339,.119192,.9503041]])
    white=a.new_tensor([.95047,1,1.08883])
    xyz=(a@mat.T)/white
    f=torch.where(xyz>(6/29)**3,xyz**(1/3),xyz*(841/108)+4/29)
    l=torch.stack((116*f[...,1]-16,500*(f[...,0]-f[...,1]),200*(f[...,1]-f[...,2])),-1)
    std,mean=torch.std_mean(l,(1,2),keepdim=True,correction=0)
    tar=a.new_tensor(tmp['lab'])
    l=(l-mean)/std.clamp_min(.01)*tar[3:]+tar[:3]
    fy=(l[...,0]+16)/116
    f=torch.stack([fy+l[...,1]/500,fy,fy-l[...,2]/200],-1)
    z=torch.where(f>6/29,f**3,(f-4/29)*(108/841))*white
    u=(z@torch.linalg.inv_ex(mat)[0].T).clamp(0,1)
    return (255*torch.where(u<=.0031308,u*12.92,1.055*u**(1/2.4)-.055)).round().byte()
def paint(x,t,method):
    if method=='clean':return x
    if method=='snmf':return transfer(*fit(x),basis(t),x.shape[1])
    return lab_align(x,basis(t))
def cachearg(arg):
    gpu,ds=arg
    torch.cuda.set_device(gpu)
    nets={m:build(m) for m in models[:5]}
    for d in ds:
        idx=fiveids(d,None)
        if d in low:idx=ids(d,'test')
        np.save(out/f'{d}_ids.npy',idx)
        buffers={}
        for j in batches(np.arange(len(idx)),128):
            x=get(d,idx[j])
            variants=[('clean',x)]
            w,h=fit(x)
            scale=torch.quantile(h,.99,dim=1).clamp_min(.01)
            for t in assigned(d):
                wt=w.new_tensor(basis(t)['w']).expand_as(w)
                ht=h*(w.new_tensor(basis(t)['q'])/scale)[:,None]
                variants.extend([('snmf_'+t,synth(wt,ht,224)),('lab_'+t,lab_align(x,basis(t)))])
            for tag,z in variants:
                for m,net in nets.items():
                    code=m+'_'+tag
                    a=encode(net,z).cpu().numpy()
                    if code not in buffers:buffers[code]=np.empty((len(idx),a.shape[1]),np.float32)
                    buffers[code][j]=a
            if j[0]%2560==0:print(d,j[0],len(idx))
        for code,a in buffers.items():
            assert np.isfinite(a).all()
            np.save(out/(d+'_'+code+'.npy'),a)
        print('ready',d)
if __name__=='__main__':
    if sys.argv[1]=='templates':
        with ProcessPoolExecutor(4) as pp:list(pp.map(estimate,[(i,pool[i::4]) for i in range(4)]))
        distances()
    else:
        sets=[['Ra','HR',low[0],low[1]],['KU',devices[3]],['MLL',devices[2],low[2]],['Ace','AML',devices[0],devices[1],low[3]]]
        with ProcessPoolExecutor(4) as pp:list(pp.map(cachearg,enumerate(sets)))
