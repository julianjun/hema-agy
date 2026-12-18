"""Losses with exact first derivatives, bounded region memory."""
from objectives import *

def swap(z):
    return torch.cat(z.chunk(2)[::-1])

def sigreg(z,step,check):
    gen=torch.Generator(device=z.device).manual_seed(step)
    a=F.normalize(torch.randn(256,256,device=z.device,generator=gen),dim=0)
    t=torch.linspace(-5,5,17,device=z.device)
    window=(-.5*t.square()).exp()
    def value(phi):
        return torch.trapezoid((phi-window).abs().square()*window,t,dim=-1).mean(-1).sum()*256
    xt=(z@a).unsqueeze(-1)*t
    ecf=torch.exp(1j*xt).mean(1).requires_grad_()
    stat=value(ecf)
    v=torch.autograd.grad(stat,ecf)[0]
    grad=((xt.cos()*v.imag[:,None]-xt.sin()*v.real[:,None])*t).mean(-1)*(17/256)
    dz=grad@a.T
    info={}
    if check:
        r=z.detach().requires_grad_()
        test=value(torch.exp(1j*((r@a).unsqueeze(-1)*t)).mean(1))
        g=torch.autograd.grad(test,r)[0]
        info=dict(grad_abs=float((g-dz).abs().max()),rate_abs=float(abs(stat.detach()-test.detach())))
    return stat.detach(),dz,info

@torch.no_grad()
def targets(t,w,temp,beta,check,info,key):
    # Row first, three marginal updates, final row normalization.
    k=[F.linear(x.bfloat16(),w.bfloat16()).float().div_(temp).exp_() for x in t.split(768)]
    def scale(power):
        c=torch.ones_like(k[0][0])
        for _ in range(3):
            s=sum(u.T@(u@c).clamp_min(1e-30).reciprocal() for u in k)
            c=(len(t)/len(c)/s.clamp_min(1e-30)).pow_(power)
        return c
    c=scale(beta)
    if check:
        hard=scale(1.)
        # Independent hard reference with explicit matrix normalization.
        ref=[u.clone() for u in k]
        for _ in range(3):
            for u in ref:u.div_(u.sum(1,keepdim=True))
            inv=sum(u.sum(0) for u in ref).reciprocal()
            for u in ref:u.mul_(inv)
        err=max((F.normalize(v,p=1,dim=1)-F.normalize(u*hard,p=1,dim=1)).abs().max() for u,v in zip(k,ref))
        info[key+'_beta1']=float(err)
        assert err<1e-5
        del ref
    for u in k:
        u.mul_(c)
        u.div_(u.sum(1,keepdim=True).clamp_min(1e-30))
    p=sum(u.sum(0) for u in k)/len(t)
    info[key+'_entropy']=-(p*p.clamp_min(1e-30).log()).sum()
    info[key+'_pp']=info[key+'_entropy'].exp()
    return k

def project(z,w,q,weight):
    loss,dx,dw=chunk_ce(z,w,q,weight,768)
    a=(z*dx).sum()+(w*dw).sum()
    return (loss*weight).sum()+(a-a.detach())

@torch.no_grad()
def region_chunks(t,tw,z,w,index,temp,valid,size=512):
    tw=tw.bfloat16()
    sw=w.bfloat16()
    def kernel(i):
        return F.linear(t[i:i+size].bfloat16(),tw).float().div_(temp).exp_()
    def prob(i):
        return F.linear(z[i:i+size].bfloat16(),sw).float().mul_(10).softmax(1)
    n=len(t)
    chunks=range(0,n,size)
    c=t.new_ones(len(w))
    for _ in range(3):
        s=torch.zeros_like(c)
        for i in chunks:
            k=kernel(i)
            s.add_(k.T@(k@c).clamp_min_(1e-30).reciprocal_())
            del k
        c=(n/len(w))/s.clamp_min_(1e-30)
    counts=torch.bincount(index,minlength=128).clamp_min(1).float()[:,None]
    ht=z.new_zeros(128,len(w))
    hs=torch.zeros_like(ht)
    for i in chunks:
        q=kernel(i).mul_(c)
        q.div_(q.sum(1,keepdim=True).clamp_min_(1e-30))
        j=index[i:i+size]
        ht.index_add_(0,j,q)
        hs.index_add_(0,j,prob(i))
        del q
    ht=swap(ht/counts)
    hs.div_(counts).clamp_min_(1e-30)
    loss=-(ht*hs.log()).sum()/valid
    dh=-ht/hs/counts/valid
    dz=torch.empty_like(z)
    dw=torch.zeros_like(w)
    for i in chunks:
        p=prob(i)
        u=dh[index[i:i+size]]
        g=(p*(u-(p*u).sum(1,keepdim=True))*10).bfloat16()
        dz[i:i+size]=g@sw
        dw.add_(g.T@z[i:i+size].bfloat16())
    return loss,dz,dw

def region(student,teacher,p,tp,sel,temp,info):
    valid=sel.any(1)
    sel=sel&(valid&swap(valid))[:,None]
    n=sel.any(1).sum()
    info['overlap']=n/128
    info['tokens']=sel.sum().float()
    if n==0:return p.new_zeros(())
    index=sel.nonzero()[:,0]
    t=teacher.patch(tp[sel])
    z=student.patch(p[sel])
    w=student.patch.weight()
    val,dz,dw=region_chunks(t,teacher.patch.weight(),z,w,index,temp,n)
    a=(dz*z).sum()+(dw*w).sum()
    return val+(a-a.detach())

def micro(mode,student,teacher,batch,temp,scale,probe,check,deriv):
    x,over,mask=batch
    with torch.no_grad():
        tc,tp=teacher(x)
        tz=teacher.patch(tp[mask])
    z,p=student(x,mask)
    sz=student.patch(p[mask])
    info={}
    if deriv:
        prev,grad,total=deriv
        codes=z if mode=='V1' else student.raw
        reg=4*(grad*codes).sum()
        if probe:info['replay']=float((codes.detach()-prev).abs().max())
    if mode=='V1':
        cls=(z-swap(tc)).square().sum(-1).mean()/2
        pat=(sz-tz).square().sum()*2/total
        align=(cls+pat)/2
        loss=align-scale*(reg-reg.detach())
        if probe:info['ratio']=ratio(scale*reg,align,z)
    else:
        beta=.5 if mode=='V5' else 1.
        def get(head,t,key):
            return targets(t,head.weight(),temp,beta,check and mode=='V5',info,key)
        q=get(teacher.cls,tc,'cls')[0]
        cls=project(z,student.cls.weight(),[swap(q)],z.new_full((128,),1/128))
        pq=get(teacher.patch,tz,'patch')
        if mode=='V2':
            for a,idx in zip(pq,mask.nonzero()[:,0].split(768)):
                a.lerp_(q[idx],.1)
        wt=(mask.sum(1,keepdim=True).clamp_min(1).reciprocal()/64).expand_as(mask)[mask]
        pat=project(sz,student.patch.weight(),pq,wt)
        loss=cls+pat
        if mode!='V4' or probe:
            ko=sum(koleo(b) for b in student.cls_input.chunk(2))
            info['koleo']=ko.detach()
        if mode=='V4':
            loss=loss+scale*(reg-reg.detach())
            if probe:info['ratio']=ratio(scale*reg,.1*ko,student.cls_input)
        else:loss=loss+.1*ko
        if mode=='V3':
            r=region(student,teacher,p,tp,over,temp,info)
            info['region']=r.detach()
            loss=loss+.4*r
    (loss/4).backward()
    info.update(cls=cls.detach(),patch=pat.detach(),loss=loss.detach())
    return info
