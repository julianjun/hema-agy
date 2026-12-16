"""Only reduced, per-image features are persisted. Masks are audit inputs only."""
import os,time,hashlib,json
from pathlib import Path
import torch
import numpy as np
from PIL import Image
import io
from .model import Bloom,CFG,ROOT,CKPT,digest,spatial,clusters
from . import data
from sklearn.metrics import adjusted_rand_score
from functools import lru_cache

WORK=ROOT/'scratch/t036-run'
CACHE=WORK/'reduced'
CACHE.mkdir(parents=True,exist_ok=True)
def tensor_noise(rows):
    keys=[int.from_bytes(hashlib.blake2b(str((a['md'],a['box'],CFG['seed'])).encode(),digest_size=8).digest(),'big') for a in rows]
    rng=np.stack([np.random.default_rng(k).random(256,dtype=np.float32) for k in keys])
    return torch.from_numpy(rng).cuda()
def maskmass(rows):
    z=[]
    for r in rows:
        im=Image.open(io.BytesIO(r['mask'])).resize((224,224),Image.Resampling.NEAREST)
        z.append(np.array(im))
    m=torch.as_tensor(np.stack(z),device='cuda')
    m=(m[:,:,:,None]==torch.arange(6,device='cuda')).float()
    return m.reshape(-1,16,14,16,14,6).mean((2,4)).reshape(-1,256,6)
def audit_cluster(m,lab,perm):
    truth=m.argmax(2).cpu().numpy()
    # ARI uses the same three anatomical regions. Ignore platelets/RBC/vacuoles here.
    out=[]
    for t,a,b in zip(truth,lab.cpu().numpy(),perm.cpu().numpy()):
        v=t<3
        def check(g):
            count=np.bincount(t[v]*3+g[v],minlength=9).reshape(3,3)
            return [adjusted_rand_score(t[v],g[v]),count.max(0).sum()/max(1,count.sum())]
        out.append(check(a)+check(b))
    return torch.tensor(out)
@lru_cache(None)
def signature():
    return [digest(p) for p in [CKPT,Path(__file__),Path(data.__file__),Path(__file__).with_name('model.py')]]
def fingerprint(name,rs):
    h=hashlib.sha256(json.dumps([signature(),CFG,name],sort_keys=True).encode())
    for r in rs:
        h.update(repr([(k,v) for k,v in r.items() if k not in ('img','mask')]).encode())
        if 'mask' in r:h.update(hashlib.sha256(r['mask']).digest())
    return h.hexdigest()
def subset(rows,x,mask):
    return [r for r,v in zip(rows,mask) if v],{k:a[mask] for k,a in x.items()}
def extract(net,name,rs,mode='base'):
    data.print_counts(name,rs)
    t=time.monotonic()
    key=fingerprint(name,rs)
    for alt in ([mode,'sphere','depth','spatial'] if mode=='base' else [mode]):
        path=CACHE/f'{name}-{alt}-{key}.pt'
        if not path.exists():continue
        rec=torch.load(path,map_location='cpu',weights_only=True)
        assert rec['key']==key and all(len(arr)==len(rec['idx']) for arr in rec['x'].values())
        print('cache',name,alt,'n',len(rec['idx']),'original seconds',round(rec['seconds'],1),flush=True)
        keep={'cls','patch','last4'} if mode=='base' else rec['x'].keys()
        ok=[rs[i] for i in rec['idx']]
        data.print_counts(name,ok)
        return ok,{k:rec['x'][k] for k in keep}
    features={}
    idx=[]
    for step,(ids,images) in enumerate(data.loader(rs)):
        valid=ids>=0
        if not valid.any():continue
        if not valid.all():images,ids=images[valid],ids[valid]
        ids=ids.tolist()
        idx.extend(ids)
        batch=[rs[i] for i in ids]
        cls,p,raw,layers=net(images)
        xs={'cls':cls,'patch':p.mean(1),'last4':torch.stack([layers[i] for i in CFG['last_four']]).mean(0)}
        if mode=='depth':
            xs.update({'L'+str(i):arr for i,arr in layers.items() if i!=12})
        if mode=='spatial':
            pools,n,cut,zero=spatial(p,raw,tensor_noise(batch))
            xs.update(pools)
            xs['removed']=cut.float()
            xs['zero']=zero.float()
            if name=='att':
                m=maskmass(batch)
                top=n.topk(13,dim=1).indices
                xs['area']=m.mean(1)
                xs['top']=m.gather(1,top[:,:,None].expand(-1,-1,6)).mean(1)
        if mode=='sphere':
            pools,lab,perm=clusters(p,tensor_noise(batch))
            xs.update(pools)
            if name=='att':xs['ari']=audit_cluster(maskmass(batch),lab,perm)
        for key2,v in xs.items():
            if key2 not in features:
                features[key2]=torch.empty((len(rs),*v.shape[1:]),dtype=torch.float16 if v.ndim>=2 and v.shape[-1]==768 else torch.float32)
            features[key2][len(idx)-len(ids):len(idx)].copy_(v)
        if step%100==0:
            print(name,mode,len(idx),'/',len(rs),'elapsed',round(time.monotonic()-t,1),flush=True)
    good=[rs[i] for i in idx]
    print('ready',name,'excluded',len(rs)-len(good),'seconds',round(time.monotonic()-t,1),flush=True)
    data.print_counts(name,good)
    assert len(good)>0
    for k,v in features.items():
        features[k]=v[:len(idx)]
        assert torch.isfinite(features[k]).all(),k
    path=CACHE/f'{name}-{mode}-{key}.pt'
    tmp=path.with_suffix('.tmp-'+str(os.getpid()))
    torch.save(dict(x=features,idx=idx,key=key,seconds=time.monotonic()-t),tmp)
    os.replace(tmp,path)
    return good,features
