import sys,time,json,os,copy,datetime
from pathlib import Path
import numpy as np
from objectives import *
from stream import Stream,augment
from stain import Bank,limit,out

def swap(x):
    return torch.cat(x.chunk(2)[::-1])

def projection(teacher,student,t,z,temp,weight,chunk=1024,monitor=False):
    q=sink(t,teacher.weight(),temp,chunk)
    w=student.weight()
    loss,dx,dw=chunk_ce(z,w,q,weight,chunk)
    if monitor:return loss
    # Surrogate with exact first derivative, actual CE for logging.
    surrogate=(dx*z).sum()+(dw*w).sum()
    return surrogate-surrogate.detach()+(loss*weight).sum(),loss

def micro(mode,student,teacher,frozen,batch,temp,scale,probe,sim_deriv=None):
    x,tx,original,mask=batch
    chosen=mask.any(1)
    plus=mode=='M2'
    sel=chosen if plus else mask
    def selected(p):
        return p[sel].reshape(-1,384)
    with torch.no_grad():
        tc,tp=teacher(tx)
        tc=swap(tc)
        tz=teacher.patch(selected(tp))
        if frozen is not None:
            with amp():target=gram(frozen.forward_features(original[~chosen])['x_norm_patchtokens'].float())
    z,p=student(x,mask)
    sz=student.patch(selected(p))
    info={}
    if sim_deriv is not None:
        prev,grad,total=sim_deriv
        cls=(z-tc).square().sum(-1).mean()/2
        pat=(sz-tz).square().sum(-1).sum()*4/(2*total)
        align=(cls+pat)/2
        penalty=-scale*4*(grad*z).sum()
        loss=align+penalty-penalty.detach()
        if probe:
            info.update(replay=float((z-prev).abs().max()),ratio=ratio(penalty,align,z))
    else:
        cls,_=projection(teacher.cls,student.cls,tc,z,temp,z.new_full((128,),1/128))
        wt=z.new_full((len(sz),),1/len(sz)) if plus else (mask.sum(1,keepdim=True).clamp_min(1).reciprocal()/64).expand_as(mask)[mask]
        pat,ce=projection(teacher.patch,student.patch,tz,sz,temp,wt)
        if plus:
            visible=~mask[chosen].flatten()
            info.update(visible=ce[visible].mean(),masked=ce[~visible].mean())
        elif mode=='B0' and probe:
            with torch.no_grad():
                v=chosen[:,None]&~mask
                vis=projection(teacher.patch,student.patch,teacher.patch(tp[v]),student.patch(p[v]),temp,
                               z.new_full((int(v.sum()),),1/int(v.sum())),monitor=True)
                info.update(visible=vis.mean(),masked=ce.mean())
        ko=sum(koleo(b) for b in student_last_cls(student,z).chunk(2))
        loss=cls+pat+.1*ko
        info.update(koleo=ko.detach())
        if frozen is not None:
            reg=F.mse_loss(gram(p[~chosen]),target.float())
            if probe:info['ratio']=ratio(scale*reg,pat,p)
            info['gram']=reg.detach()
            loss=loss+scale*reg
    (loss/4).backward()
    info.update(cls=cls.detach(),patch=pat.detach(),loss=loss.detach())
    return info

def student_last_cls(student,z):
    return student.cls_input

def health(net):
    from common import meta,ids,features,norm,f1_score
    y=np.asarray([r['label'] for r in meta('WB')])
    def subset(side):
        a=ids('WB',side)
        return np.concatenate([a[y[a]==k][:24] for k in sorted(set(y))])
    tr,va=subset('train'),subset('val')
    assert not set(tr)&set(va)
    from measure import change_size
    from encoder import encode
    from common import get
    @torch.no_grad()
    def feat(ix):
        return encode(net,change_size(get('WB',ix),224)).cpu().numpy()
    a,b=feat(tr),feat(va)
    assert np.isfinite(a).all() and np.isfinite(b).all() and a.std(0).mean()>1e-6
    result=dict(n=len(va),std=float(b.std(0).mean()),f1=f1_score(y[va],y[tr][(norm(b)@norm(a).T).argmax(1)],average='macro'))
    print('val health',result)
    return result

def atomic(path,contents):
    temp=path.with_suffix('.part')
    temp.write_text(json.dumps(contents,indent=2))
    temp.replace(path)

def train(mode,pool,base,steps,config):
    smoke=steps==200
    sim=mode=='M4'
    limit(8.8 if sim else 12.5)
    torch.set_num_threads(2)
    torch.manual_seed(20261218)
    assert (pool/'ready').exists()
    if mode=='M1':assert (base/'ready').exists()
    if steps==4000:
        assert config['passed'] and config['mode']==mode
    scale=config.get('scale',.05/256 if sim else 2.)
    data=iter(torch.utils.data.DataLoader(Stream(pool,steps),batch_size=None,num_workers=8,pin_memory=True,prefetch_factor=2))
    bank=Bank(base) if mode=='M1' else None
    test=check_chunks() if mode=='M2' and smoke else None
    student=Model(sim).train()
    teacher=copy.deepcopy(student).eval().requires_grad_(False)
    if mode in ("M2","M4"):
        from torch.utils.checkpoint import checkpoint
        for block in student.net.blocks[:6]:
            block.forward=lambda x,fn=block.forward: checkpoint(fn,x,use_reentrant=False,preserve_rng_state=False) if torch.is_grad_enabled() else fn(x)
    if not sim:
        def remember(module,args):student.cls_input=args[0]
        student.cls.register_forward_pre_hook(remember)
    frozen=backbone() if mode=='M3' else None
    a=list(student.parameters());b=list(teacher.parameters())
    opt=torch.optim.AdamW([{'params':[p for p in a if p.ndim>=2]},{'params':[p for p in a if p.ndim<2],'weight_decay':0.}],fused=True)
    print('start',mode,steps,scale)
    timers=[];ratios=[];waits=[]
    for step in range(1,steps+1):
        start=time.monotonic()
        sched=.5-.5*math.cos(math.pi*(step-1)/3999)
        lr=1e-4*(step/400 if step<=400 else .5+.5*math.cos(math.pi*(step-400)/3600))
        for group in opt.param_groups:group['lr']=lr
        opt.param_groups[0]['weight_decay']=.04+.16*sched
        temp=.04+.03*min(1,step/600)
        momentum=.994+.0055*sched
        opt.zero_grad(set_to_none=True)
        probe=step==1 or step%50==0
        record={}
        held=[];wait=0.
        def receive():
            nonlocal wait
            t=time.monotonic()
            item=next(data)
            wait+=time.monotonic()-t
            return augment(item,bank)
        if sim:
            held=[receive() for _ in range(4)]
            with torch.no_grad():
                codes=torch.cat([student(x,m)[0].view(2,64,256) for x,_,_,m in held],1)
                total=sum(v[3].sum() for v in held)
            val,dz,extra=rate(codes,smoke and step==1,probe)
            record.update(extra,rate=float(val))
            if smoke and step==1:
                print('rate check',extra)
                assert max(extra['grad_abs'],extra['rate_abs'])<1e-5
        logs=[]
        for j in range(4):
            deriv=None
            if sim:deriv=tuple(v[:,64*j:64*j+64].reshape(-1,256) for v in [codes,dz])+(total,)
            logs.append(micro(mode,student,teacher,frozen,held[j] if sim else receive(),temp,scale,probe,deriv))
        for k in logs[0]:record[k]=float(sum(v[k] for v in logs)/4)
        if 'ratio' in record:ratios.append(record['ratio'])
        if sim:
            if probe:assert max(v['replay'] for v in logs)<1e-5
            record['loss']-=scale*float(val)
        record['grad']=float(nn.utils.clip_grad_norm_(a,3.,error_if_nonfinite=True))
        assert all(math.isfinite(v) for v in record.values())
        opt.step()
        with torch.no_grad():torch._foreach_lerp_(b,a,1-momentum)
        torch.cuda.synchronize()
        timers.append(time.monotonic()-start)
        waits.append(wait)
        record.update(step=step,lr=lr,ema=momentum,time=timers[-1],wait=wait,reserved=torch.cuda.max_memory_reserved()/2**30)
        with (out/'steps.jsonl').open('a') as f:print(json.dumps(record),file=f)
        if step<=3 or step%25==0:print(mode,record)
        if step%1000==0:
            p=out/f'ema{step}.pt'
            torch.save(teacher.net.state_dict(),p.with_suffix('.tmp'))
            p.with_suffix('.tmp').replace(p)
            if bank:atomic(out/'donors.json',dict(zip(bank.names,bank.count.tolist())))
    if smoke:
        healthstats=health(teacher.net)
        if ratios:
            median=float(np.median(ratios))
            assert np.isfinite(median) and median>0
            if median<.06 or median>5:scale*=.55/median
        med,p95=np.percentile(timers,[50,95])
        assert torch.cuda.max_memory_reserved()/2**30<=(10 if sim else 14)
        result=dict(passed=True,mode=mode,scale=scale,ratios=ratios,seconds=med,p95=p95,wait=float(np.mean(waits)),
            training_hours=[4000*float(t)/3600 for t in (med,p95)],peak_reserved=torch.cuda.max_memory_reserved()/2**30,
            peak_allocated=torch.cuda.max_memory_allocated()/2**30,chunk_errors=test,health=healthstats)
        print(result)
        atomic(out/'gate.json',result)
    (out/'done').touch()
if __name__=='__main__':
    mode,pool,base,n,*cfg=sys.argv[1:]
    train(mode,Path(pool),Path(base),int(n),json.loads(Path(cfg[0]).read_text()) if cfg else {})
