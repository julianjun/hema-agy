"""Frozen public DinoBloom-B. No network calls and no fit on query data."""
import os, sys, json, hashlib
from pathlib import Path
import torch
from torch import nn

ROOT = Path(os.environ['RH_PROJECT'])
CFG = json.loads((ROOT/'configs/cls_readout/round.json').read_text())
MODELS = Path(os.getenv('BLOOM_MODELS',Path.home()/'models/dinobloom'))
CKPT = MODELS/CFG['model']/'pytorch_model_b.bin'
DINO = MODELS/'source'/('facebookresearch-dinov2-'+CFG['source'])
def digest(path):
    with open(path,'rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

class Bloom:
    def __init__(self):
        assert torch.cuda.device_count()==1, 'set CUDA_VISIBLE_DEVICES to one GPU'
        sys.path.insert(0,str(DINO))
        from dinov2.hub.backbones import dinov2_vitb14
        m=dinov2_vitb14(pretrained=False)
        m.pos_embed=nn.Parameter(torch.zeros(1,257,768))
        m.load_state_dict(torch.load(CKPT,map_location='cpu',weights_only=True),strict=True)
        assert len(m.blocks)==12 and m.num_register_tokens==0
        self.model=m.eval().requires_grad_(False).cuda()
        self.mu=torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None]
        self.std=torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
        self.buf={}
        def save(layer):
            def hook(module,inputs,out):
                self.buf[layer]=out[:,0].clone()
            return hook
        for i in sorted(set(CFG['single_layers']+CFG['last_four'])):
            m.blocks[i-1].register_forward_hook(save(i))
        print('Frozen B/14',digest(CKPT),m.num_register_tokens,m.pos_embed.shape,torch.cuda.get_device_name(),flush=True)

    @torch.no_grad()
    def __call__(self,batch):
        x=batch.to('cuda',non_blocking=True).permute(0,3,1,2).float().div_(255.)
        x=(x-self.mu)/self.std
        with torch.autocast('cuda',dtype=torch.float16):
            d=self.model.forward_features(x)
        cls=d['x_norm_clstoken'].float()
        patch=d['x_norm_patchtokens'].float()
        raw=d['x_prenorm'][:,1:].float()
        assert patch.shape[1:]==(256,768) and raw.shape==patch.shape
        layers={i:self.model.norm(y.float()) for i,y in self.buf.items()}
        return cls,patch,raw,layers

def spatial(p,raw,noise):
    norm=raw.norm(dim=-1)
    med=norm.quantile(.5,dim=1,keepdim=True)
    cutoff=med+CFG['mad_factor']*(norm-med).abs().quantile(.5,dim=1,keepdim=True)
    ok=norm<=cutoff
    num=(~ok).sum(1,keepdim=True)
    rand=noise.argsort(1).argsort(1)>=num
    w=(cutoff/norm.clamp_min(CFG['epsilon'])).clamp_max(1)
    zero=w.sum(1)==0
    w[zero]=1.
    def pool(w):
        w=w.float()
        return ((w/w.sum(1,keepdim=True))[:,None,:]@p).squeeze(1)
    return {'trim':pool(ok),'random':pool(rand),'soft':pool(w)},norm,num,zero

def clusters(p,noise):
    """Spherical Lloyd updates. Repair empties with the least aligned eligible points."""
    x=nn.functional.normalize(p,dim=2)
    b,n,d=x.shape
    k=CFG['k']
    row=torch.arange(b,device=x.device)
    # Uniform seeded start, then farthest directions.
    c=x[row,noise.argmin(1)][:,None]
    for _ in range(k-1):
        idx=(x@c.transpose(1,2)).amax(2).argmin(1)
        c=torch.cat([c,x[row,idx][:,None]],1)
    def indicators(labels):
        return (labels[:,:,None]==torch.arange(k,device=x.device)).float()
    for _ in range(CFG['kmeans_iterations']):
        val,lab=(x@c.transpose(1,2)).max(2)
        counts=indicators(lab).sum(1)
        for j in range(k):
            eligible=counts.gather(1,lab)>1
            idx=val.masked_fill(~eligible,2.).argmin(1)
            old=lab[row,idx]
            new=torch.where(counts[:,j]==0,j,old)
            lab[row,idx]=new
            counts[row,old]-=1
            counts[row,new]+=1
        mat=indicators(lab).transpose(1,2)
        c=nn.functional.normalize(mat@x,dim=2)
    perm=noise.argsort(1)
    shuffled=lab.gather(1,perm)
    even=perm%k
    def pool(y):
        a=indicators(y).transpose(1,2)
        return nn.functional.layer_norm((a@p)/a.sum(2,keepdim=True),(d,))
    return {'sphere':pool(lab),'even':pool(even),'shuffle':pool(shuffled)},lab,shuffled
