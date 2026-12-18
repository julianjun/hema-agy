from color import DONORS,transfer
from models3 import *
from design import *
from extract import pixels,read_images
from torchvision.transforms._functional_tensor import _rgb2hsv,_hsv2rgb
from class3 import logits,predictions,cm_score,save_csv,features,encode_y
from functools import lru_cache
from collections import defaultdict
import time
import math
@lru_cache(None)
def pairs(d):
    base=next(R.glob('E2/*pairs/ready')).parent
    if d=='ES':base=next(R.glob('E2/*refit/refit.csv')).parent
    return dict(np.load(base/f'{d}.npz'))
def views(new):
    return ['clean','self','gray']+[k+'1' for k in DONORS]+([] if new else [k+'5' for k in DONORS]+['hue45','hue90','low','high'])
def shift(x,d,ii,key):
    if key=='clean':return x
    v=x.permute(0,3,1,2).contiguous()
    if key=='gray':
        z=(v.float()*v.new_tensor([.299,.587,.114],dtype=torch.float32)[None,:,None,None]).sum(1,keepdim=True).expand_as(v)
    elif key.startswith('hue'):
        hsv=_rgb2hsv(v.float()/255)
        hsv[:,0]=(hsv[:,0]+int(key[3:])/360)%1
        z=_hsv2rgb(hsv)*255
    elif key in ('low','high'):
        img=v.float()
        freq=torch.fft.rfft2(img)
        n=img.shape[-1]
        f=torch.fft.fftfreq(n,device=x.device)[:,None]**2+torch.fft.rfftfreq(n,device=x.device)[None,:]**2
        low=torch.fft.irfft2(freq*(f<=(1/12)**2),s=img.shape[-2:])
        z=low if key=='low' else img-low+127.5
    else:
        partner='D1' if key=='self' else key[:-1]
        alpha=0. if key=='self' else (1. if key[-1]=='1' else .5)
        w,b=[torch.as_tensor(pairs(d)[q][ii],device='cuda') for q in ('w',partner)]
        z,_=transfer(v,w,b,alpha)
    return z.round().clamp_(0,255).byte().permute(0,2,3,1).contiguous() if z.dtype!=torch.uint8 else z.permute(0,2,3,1).contiguous()
def resize(x,n):
    if x.shape[1]==n:return x
    return F.interpolate(x.permute(0,3,1,2).float(),(n,n),mode='bicubic',align_corners=False).round().clamp_(0,255).byte().permute(0,2,3,1).contiguous()
def layers(net):
    data=[];hooks=[]
    def hook(mod,inp,y):data.append(y[:,0].float().clone())
    if hasattr(net,'blocks'):
        for b in net.blocks:hooks.append(b.register_forward_hook(hook))
    return data,hooks
def cka(a,b):
    a=a-a.mean(0);b=b-b.mean(0)
    return float((a.T@b).square().sum()/((a.T@a).norm()*(b.T@b).norm()).clamp_min(1e-12))
def drift(a,b):
    return [dict(layer=i+1,cka=cka(x,y),cos=float(F.cosine_similarity(x,y).mean())) for i,(x,y) in enumerate(zip(a,b))]
def batch_cls(m,net,d,base,folder,dest):
    dest.mkdir(exist_ok=True,parents=True)
    new=m in NEW
    n=len(pairs(d)['ids'])
    df=meta(d)
    ix=df.reset_index().set_index('row').loc[pairs(d)['ids'],'index'].to_numpy()
    assert set(df.split.iloc[ix])=={'test'}
    names=sorted(set(df.label))
    y=encode_y(d,df,names)[ix]
    original=features(base,d)
    train=original[(df.split=='train').to_numpy()]
    mu=train.mean(0);sd=train.std(0)
    heads=torch.load(folder/d/'heads.pt',map_location='cuda',weights_only=True)
    total=[];curves=[];byclass=[];clean={}
    for key in views(new):
        tic=time.monotonic()
        stack=[];trace=[]
        for j in range(0,n,96):
            ii=np.arange(j,min(j+96,n))
            v=torch.as_tensor(pixels(d)[pairs(d)['ids'][ii]],device='cuda')
            x=shift(v,d,ii,key)
            if d=='EC':
                x=torch.as_tensor(np.stack([cv2.resize(a,(224,224),interpolation=cv2.INTER_CUBIC) for a in x.cpu().numpy()]),device='cuda')
            codes,hooks=layers(net) if j<384 and key in ['clean']+[k+'1' for k in DONORS] else ([],[])
            stack.append(encode(net,x))
            for h in hooks:h.remove()
            if codes:trace.append(torch.stack(codes))
        feat=torch.cat(stack)
        assert feat.isfinite().all()
        if key=='clean':
            ref=feat
            if trace:reftrace=torch.cat(trace,1)
        elif trace:
            curves.extend(dict(view=key,**r) for r in drift(reftrace,torch.cat(trace,1)))
        dist=1-F.cosine_similarity(ref,feat).cpu().numpy()
        for h,head in heads.items():
            for aligned in ([False,True] if key in [k+'1' for k in DONORS] else [False]):
                zz=(feat-feat.mean(0))*sd/feat.std(0).clamp_min(1e-6)+mu if aligned else feat
                pred,conf,loss,margin=predictions(logits(zz,head),y)
                if key=='clean':clean[h]=(pred,margin)
                cm,rec,f1=cm_score(y,pred.astype(int),len(names))
                flip=pred!=clean[h][0]
                delta=margin-clean[h][1]
                info=dict(view=key,head=h,aligned=aligned)
                total.append(dict(**info,n=n,macro=f1.mean(),ba=rec.mean(),flip=flip.mean(),margin_delta=delta.mean(),cosdist=dist.mean()))
                byclass.extend(dict(**info,label=name,n=cm[i].sum(),recall=rec[i],f1=f1[i],flip=flip[y==i].mean()) for i,name in enumerate(names))
                save_csv(pd.DataFrame(dict(ix=ix,y=y,pred=pred.astype(int),confidence=conf,loss=loss,margin=margin,delta=delta,flip=flip,cosdist=dist)),dest/f'{key}_{h}_{int(aligned)}.csv.gz')
        print('color',m,d,key,time.monotonic()-tic)
    for name,values in [('summary',total),('classes',byclass),('layers',curves)]:
        pd.DataFrame(values).to_csv(dest/(name+'.csv'),index=False)
    (dest/'complete').touch()
