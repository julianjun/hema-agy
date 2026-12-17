"""DINO heads and memory-bounded loss derivatives for R002."""
import math,types,torch
from torch import nn
from torch.nn import functional as F
from encoder import build

def attention(self,x,attn_bias=None):
    assert attn_bias is None
    b,n,c=x.shape
    q,k,v=self.qkv(x).reshape(b,n,3,self.num_heads,c//self.num_heads).permute(2,0,3,1,4).unbind(0)
    z=F.scaled_dot_product_attention(q,k,v)
    return self.proj_drop(self.proj(z.transpose(1,2).reshape(b,n,c)))

def backbone():
    net=build('DINOv2')
    for b in net.blocks:b.attn.forward=types.MethodType(attention,b.attn)
    return net

def amp():
    return torch.autocast('cuda',dtype=torch.bfloat16,cache_enabled=False)

class Head(nn.Module):
    def __init__(self,sim):
        super().__init__()
        self.mlp=nn.Sequential(nn.Linear(384,2048),nn.GELU(),nn.Linear(2048,2048),nn.GELU(),nn.Linear(2048,256))
        for m in self.mlp:
            if isinstance(m,nn.Linear):
                nn.init.trunc_normal_(m.weight,std=.02)
                nn.init.zeros_(m.bias)
        if not sim:
            self.v=nn.Parameter(torch.empty(65536,256).uniform_(-1/16,1/16))
            self.g=nn.Parameter(torch.ones(65536,1))
    def weight(self):
        return self.g*F.normalize(self.v,dim=1)
    def forward(self,x):
        with amp(): y=self.mlp(x)
        return F.normalize(y.float(),dim=-1)

class Model(nn.Module):
    def __init__(self,sim):
        super().__init__()
        self.net=backbone().requires_grad_(True)
        self.cls=Head(sim).cuda()
        self.patch=Head(sim).cuda()
    def forward(self,x,mask=None):
        with amp():a=self.net.forward_features(x,mask)
        return self.cls(a['x_norm_clstoken']),a['x_norm_patchtokens']

@torch.no_grad()
def sink(z,w,temp,chunk,prec=torch.bfloat16):
    # The global column sum spans every chunk. Row sums are local to one token.
    q=[]
    for b in z.split(chunk):
        logits=F.linear(b.to(prec),w.to(prec))
        q.append(logits.float().div_(temp).exp_())
    for _ in range(3):
        scale=sum(t.sum(0) for t in q).clamp_min_(1e-25).reciprocal_()
        for t in q:
            t.mul_(scale)
            t.div_(t.sum(1,keepdim=True).clamp_min_(1e-25))
    return q

@torch.no_grad()
def chunk_ce(z,w,q,weight,chunk,prec=torch.bfloat16):
    # Analytic CE backward. Accumulate weight gradients in fp32, one chunk at a time.
    dz=torch.empty_like(z)
    dw=torch.zeros_like(w)
    loss=[]
    offset=0
    wb=w.to(prec)
    for b in z.split(chunk):
        t=q.pop(0)
        end=offset+len(b)
        x=b.to(prec)
        logp=F.linear(x,wb).float().mul_(10).log_softmax(1)
        loss.append(-(t*logp).sum(1))
        grad=logp.exp_().sub_(t).mul_(weight[offset:end,None]*10).to(prec)
        dz[offset:end]=grad@wb
        dw.add_(grad.T@x)
        offset=end
    return torch.cat(loss),dz,dw

def check_chunks():
    return [compare(p) for p in (torch.float32,torch.bfloat16)]

def compare(prec):
    torch.manual_seed(129)
    z=F.normalize(torch.randn(128,256,device='cuda'),dim=-1)
    t=F.normalize(torch.randn_like(z),dim=-1)
    w=F.normalize(torch.randn(65536,256,device='cuda'),dim=-1)
    ref=(t.to(prec)@w.to(prec).T).float().div(.04).exp()
    for _ in range(3):
        ref=ref/ref.sum(0)
        ref=ref/ref.sum(1,keepdim=True)
    q=sink(t,w,.04,32,prec)
    err=(torch.cat(q)-ref).abs().max().item()
    weights=torch.full((128,),1/128,device='cuda')
    l,a,b=chunk_ce(z,w,q,weights,32,prec)
    logits=F.linear(z.requires_grad_().to(prec),w.requires_grad_().to(prec))
    loss=-(ref*(logits.float()*10).log_softmax(1)).sum(1)
    u,v=torch.autograd.grad(loss.mean(),(z,w))
    diff=[err,(loss-l).abs().max().item(),(a-u).abs().max().item(),(b-v).abs().max().item()]
    print('target, loss, input and weight grad max errors',prec,diff)
    assert max(diff)<(1e-5 if prec==torch.float32 else 5e-5),diff
    return diff

def rate(z,check=False,stats=False):
    # z: 2 x 256 x 256, compute the per-view rate and its gradient before averaging.
    assert z.shape==(2,256,256)
    a=1/.05**2
    mat=(torch.eye(256,device=z.device)+a*(z.mT@z)).requires_grad_()
    chol=torch.linalg.cholesky(mat)
    val=chol.diagonal(dim1=-1,dim2=-2).log().sum(1).mean()
    # dR/dZ = Z (dR/dG + dR/dG^T) * a. Apply the Cholesky VJP
    # only to the small SPD matrix, independent of the student graph.
    left=torch.autograd.grad(val,mat)[0]*a
    grad=(z@left)+(z@left.mT)
    val=val.detach()
    mat=mat.detach()
    log={}
    if check:
        r=z.detach().requires_grad_()
        exact=torch.linalg.slogdet(torch.eye(256,device=z.device)+a*(r.mT@r))[1].mean()/2
        g=torch.autograd.grad(exact,r)[0]
        # Float32 logdet/solve may differ in the ill-conditioned unscaled rate.
        # Compare unweighted gradients with the same SPD factorization as the forward.
        ref=torch.linalg.cholesky(torch.eye(256,device=z.device)+a*(r.mT@r))
        ref=ref.diagonal(dim1=-1,dim2=-2).log().sum(1).mean()
        d=torch.autograd.grad(ref,r)[0]
        log.update(rate_abs=float(abs(val-ref.detach())),grad_abs=float((grad-d).abs().max()),
                   lu_grad_abs=float((grad-g).abs().max()))
    if stats:
        p=torch.linalg.svdvals(z)
        p=p/p.sum(1,keepdim=True)
        log.update(rank_fraction=float((-p*p.clamp_min(1e-20).log()).sum(1).exp().mean()/256),
                   condition=float(torch.linalg.cond(mat).mean()))
    return val,grad,log

def koleo(x):
    x=F.normalize(x.float(),dim=-1)
    with torch.no_grad():idx=(x@x.T).fill_diagonal_(-2).argmax(1)
    return -(F.pairwise_distance(x,x[idx])+1e-8).log().mean()

def gram(x):
    z=F.normalize(x.float(),dim=-1)
    return z@z.mT

def ratio(a,b,x):
    def size(v):return torch.autograd.grad(v,x,retain_graph=True)[0].norm()
    return float(size(a)/size(b).clamp_min(1e-20))
