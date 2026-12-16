"""Common frozen backbone, paired resampling and local reporting."""
import sys, hashlib, csv, gc, os, json, time, random, math
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from safetensors.torch import load_file
from .io38 import P,ROOT,OUT,SEED,BAG,log,array,meta,save,load,sha,cv2
sys.path.insert(0,str(Path.home()/'models/dinobloom/source/facebookresearch-dinov2-7764ea0'))
from dinov2.hub.backbones import dinov2_vits14,dinov2_vitb14

CFG=load(ROOT/'configs/t038/run.json')
MODELS=['dino-s','bloom-s','red-s','dino-b','bloom-b','red-b']
SCALED=MODELS+['bloom-518']
def seed(s=42):
    torch.manual_seed(s);random.seed(s);np.random.seed(s)
    torch.backends.cuda.matmul.allow_tf32=True
    torch.set_num_threads(2)
def convert(s):
    out={}
    for k,v in s.items():
        if 'attention.attention.' in k:continue
        k=k.replace('embeddings.patch_embeddings.projection','patch_embed.proj').replace('embeddings.','').replace('position_embeddings','pos_embed')
        k=k.replace('encoder.layer.','blocks.').replace('attention.output.dense','attn.proj').replace('layernorm.','norm.')
        for j in (1,2):k=k.replace(f'layer_scale{j}.lambda1',f'ls{j}.gamma')
        out[k]=v
    for i in range(12):
        for w in ('weight','bias'):
            out[f'blocks.{i}.attn.qkv.{w}']=torch.cat([s[f'encoder.layer.{i}.attention.attention.{k}.{w}'] for k in ('query','key','value')])
    return out

def backbone(name,training_start=False,snapshot=None):
    tag,variant=name.split('-')
    small=variant=='s'; home=Path.home()
    if tag=='bloom':
        path=home/'models/dinobloom'/CFG['bloom']/('pytorch_model_'+('s' if small else 'b')+'.bin')
        s=torch.load(path,map_location='cpu',weights_only=True)
    else:
        path=home/'home/hema-foundation/models'/('dinov2' if tag=='dino' else 'reddino')/('small' if small else 'base')/'model.safetensors'
        s=load_file(str(path))
        if tag=='dino':s=convert(s)
        else:s['mask_token']=torch.zeros(1,s['cls_token'].shape[-1])
    if training_start or snapshot:
        pos=s['pos_embed']
        v=F.interpolate(pos[:,1:].transpose(1,2).reshape(1,-1,37,37),size=(16,16),mode='bicubic',align_corners=False)
        s['pos_embed']=torch.cat([pos[:,:1],v.flatten(2).transpose(1,2)],1)
    if snapshot:
        path=Path(snapshot)
        s=torch.load(path,map_location='cpu',weights_only=True)
    with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    side=14*math.isqrt(s['pos_embed'].shape[1]-1)
    model=(dinov2_vits14 if small else dinov2_vitb14)(pretrained=False,img_size=side)
    model.load_state_dict(s,strict=True)
    model._src=digest
    log('model',name,side,model.embed_dim,digest)
    return model.eval().requires_grad_(False).cuda()

def norm(x):
    return (x.float()/255.-x.new_tensor([.485,.456,.406],dtype=torch.float32)[None,:,None,None])/x.new_tensor([.229,.224,.225],dtype=torch.float32)[None,:,None,None]

def batches(x,idx=None,batch=None,transform=None):
    n=len(idx) if idx is not None else len(x)
    bs=batch or (144 if x.shape[1]==224 else 32)
    for start in range(0,n,bs):
        a=x[start:start+bs] if idx is None else x[idx[start:start+bs]]
        v=torch.as_tensor(a,device='cuda').permute(0,3,1,2)
        if transform is not None:v=transform(v)
        yield norm(v)
def imgs(k,name):
    return array(k+('-518' if name=='bloom-518' else ''))
def indices(rows,s):
    return np.flatnonzero([a['s']==s for a in rows])
def rank(z):
    v=torch.as_tensor(z,dtype=torch.float64,device='cuda')
    s=torch.linalg.eigvalsh(v.T@v).clamp_min(0).sqrt()
    p=s/s.sum().clamp_min(1e-12)
    return float((-(p*p.clamp_min(1e-12).log()).sum()).exp())
@torch.no_grad()
def features(m,x,idx=None,transform=None,mean=False):
    a=[];b=[]
    with torch.autocast('cuda',dtype=torch.bfloat16):
        for v in batches(x,idx,transform=transform):
            out=m.forward_features(v)
            a.append(out['x_norm_clstoken'].float().clone())
            if mean:b.append(out['x_norm_patchtokens'].float().mean(1))
    return (torch.cat(a),torch.cat(b)) if mean else torch.cat(a)

def csvwrite(p,rows):
    if not rows:return
    cols=list(dict.fromkeys(k for r in rows for k in r))
    with open(p,'w',newline='') as f:
        w=csv.DictWriter(f,cols);w.writeheader();w.writerows(rows)
def clean_name(s):
    return ''.join(c if c.isalnum() or c in '-_.' else '_' for c in s)[:128]
def measure(a,kind):
    a=np.asarray(a,dtype='float64')
    if kind=='mean':return a[...,0]/np.maximum(a[...,1],1e-15)
    n=a.shape[-1]//3
    tp,g,p=np.split(a,3,-1)
    if kind=='iou':return (tp/np.maximum(g+p-tp,1)).mean(-1)
    return (2*tp/np.maximum(g+p,1)).mean(-1)
def aggregate(rows,ids=None):
    if ids is None:return rows
    u,inv=np.unique(ids,return_inverse=True)
    if len(u)==len(ids):return rows
    out=np.zeros((len(u),rows.shape[1]),'float64');np.add.at(out,inv,rows)
    return out
def bootstrap(a,kind):
    out=[];rng=np.random.default_rng(SEED)
    for start in range(0,1000,40):
        ids=rng.integers(0,len(a),(40,len(a)),dtype=np.int32)
        weights=np.bincount((ids+np.arange(40,dtype=np.int32)[:,None]*len(a)).ravel(),minlength=40*len(a)).reshape(40,-1)
        out.append(measure(weights@a,kind))
    return np.concatenate(out)

class Report:
    def __init__(self,job):
        self.job=job;self.start=time.time();self.rows=[];self.aux=[];self.pairs=[]
        self.private=P/os.environ['RH_EXP_ID'];self.private.mkdir(exist_ok=True,parents=True,mode=0o700)
        self.samples={};self.weights={}
    def add(self,model,task,metric,value,**kw):
        v=float(value)
        if not math.isfinite(v):raise ValueError((model,task,metric,v))
        d=dict(model=model,task=task,metric=metric,value=v,**kw)
        self.rows.append(d)
        return d
    def ci(self,model,task,metric,data,kind='mean',groups=None,**kw):
        a=aggregate(np.asarray(data,dtype=float),groups)
        boot=bootstrap(a,kind)
        return self.dist(model,task,metric,float(measure(a.sum(0),kind)),boot,len(a),**kw)
    def dist(self,model,task,metric,value,boot,units,**kw):
        lo,hi=np.percentile(boot,[2.5,97.5]);rec=self.add(model,task,metric,value,n_units=units,lo=lo,hi=hi,**kw)
        self.samples[model,task,metric]=(float(value),boot)
        return rec
    def examples(self,tag,x,ix,labels):
        if not len(ix):return
        arr=[]
        for i,k in enumerate(ix[:8]):
            a=cv2.resize(x[int(k)],(176,176))[:,:,::-1].copy()
            cv2.putText(a,str(labels[i])[:25],(2,15),cv2.FONT_HERSHEY_SIMPLEX,.36,(0,200,0),1)
            arr.append(a)
        cv2.imwrite(str(self.private/(clean_name(tag)+'.jpg')),np.hstack(arr))
    def flush(self):
        csvwrite(OUT/'scores.csv',self.rows);csvwrite(OUT/'slices.csv',self.aux)
        save(OUT/'weights.json',self.weights)
        log('saved',self.job,len(self.rows),round(time.time()-self.start,1),'seconds')
    def finish(self):
        self.flush()
        for (m,t,k),(v,b) in self.samples.items():
            ref=[]
            if m.startswith('bloom-') and m!='bloom-518':ref=['dino-'+m[-1],'red-'+m[-1]]
            if m=='bloom-518' and self.job!='e6b':ref=['bloom-b']
            if m.endswith('_shift'):ref=[m[:-6]]
            if m.startswith(('A-','B-','C-')):
                ref=['base'] if m[0]=='A' else ['A-'+m.split('-')[-1]]
            if m in ('F0','F1','F2','F3'):
                ref={'F0':['base'],'F1':['F0'],'F2':['F1'],'F3':['F2','F1']}[m]
            for r in ref:
                if (r,t,k) not in self.samples:continue
                v0,b0=self.samples[r,t,k]
                lo,hi=np.percentile(b-b0,[2.5,97.5])
                self.pairs.append(dict(model=m,ref=r,task=t,metric=k,delta=v-v0,lo=lo,hi=hi))
        csvwrite(OUT/'paired.csv',self.pairs)
        overall={d['task']+'_'+d['model']+'_'+d['metric']:d['value'] for d in self.rows if 'lo' in d}
        save(OUT/'metrics.json',dict(overall=overall or {'rows':len(self.rows)}))
        log('complete',self.job,'rows',len(self.rows),'contrasts',len(self.pairs),'peak_GB',torch.cuda.max_memory_allocated()/1e9)

