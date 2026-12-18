import sys,time,json,os,copy
from pathlib import Path
import numpy as np
from loss3 import *
from views3 import Stream,augment
from stain import limit,out
from torch.utils.checkpoint import checkpoint

def atomic(path,contents):
    temp=path.with_suffix('.part')
    temp.write_text(json.dumps(contents,indent=2))
    temp.replace(path)

def train(mode,pool,steps,config):
    smoke=steps==200
    sim=mode=='V1'
    sig=mode=='V4'
    limit(12.9)
    torch.set_num_threads(1)
    torch.manual_seed(20261219)
    assert (pool/'ready').exists()
    if steps==4000:
        assert config['passed'] and config['mode']==mode
    scale=config.get('scale',.05/256 if sim else .00001)
    data=iter(torch.utils.data.DataLoader(Stream(pool,steps),batch_size=None,num_workers=6 if smoke else 2,pin_memory=True,prefetch_factor=2))
    student=Model(sim).train()
    if mode=='V2':student.patch=student.cls
    teacher=copy.deepcopy(student).eval().requires_grad_(False)
    for block in student.net.blocks[:6]:
        block.forward=lambda x,fn=block.forward: checkpoint(fn,x,use_reentrant=False,preserve_rng_state=False) if torch.is_grad_enabled() else fn(x)
    def remember(module,args):
        if len(args[0])==128:student.cls_input=args[0]
    student.cls.register_forward_pre_hook(remember)
    if sig:
        def pre_norm(module,args,output):student.raw=output.float()
        student.cls.mlp.register_forward_hook(pre_norm)
    a=list(student.parameters());b=list(teacher.parameters())
    opt=torch.optim.AdamW([{'params':[p for p in a if p.ndim>=2]},{'params':[p for p in a if p.ndim<2],'weight_decay':0.}],fused=True)
    print('start',mode,steps,scale)
    timers=[];ratios=[];waits=[];checks={}
    for step in range(1,steps+1):
        start=time.monotonic()
        sched=.5-.5*math.cos(math.pi*(step-1)/3999)
        lr=1e-4*step/400 if step<=400 else 1.e-6+9.9e-5*(.5+.5*math.cos(math.pi*(step-400)/3600))
        for group in opt.param_groups:group['lr']=lr
        opt.param_groups[0]['weight_decay']=.04+.36*sched
        temp=.04+.03*min(1,(step-1)/399)
        momentum=.994+.0055*sched
        opt.zero_grad(set_to_none=True)
        probe=step==1 or step%50==0
        check=smoke and step==1
        record={}
        held=[];wait=0.
        def receive():
            nonlocal wait
            t=time.monotonic()
            item=next(data)
            wait+=time.monotonic()-t
            return augment(item)
        if sim or sig:
            held=[receive() for _ in range(4)]
            with torch.no_grad():
                samples=[]
                for x,_,m in held:
                    code=student(x,m)[0]
                    samples.append((code if sim else student.raw).view(2,64,256))
                codes=torch.cat(samples,1)
                total=sum(v[2].sum() for v in held)
            val,dz,extra=rate(codes,check,probe) if sim else sigreg(codes,step,check)
            record.update(extra,regularizer=float(val))
            if check:
                print('derivative',extra)
                assert max(extra['grad_abs'],extra['rate_abs'])<1e-5
                checks.update(extra)
        logs=[]
        for j in range(4):
            deriv=None
            if held:deriv=tuple(v[:,64*j:64*j+64].reshape(-1,256) for v in [codes,dz])+(total,)
            logs.append(micro(mode,student,teacher,held[j] if held else receive(),temp,scale,probe and smoke,check and j==0,deriv))
        for k in logs[0]:
            if k.endswith('beta1'):checks[k]=logs[0][k]
            else:record[k]=float(sum(v[k] for v in logs)/4)
        if 'ratio' in record:ratios.append(record['ratio'])
        if held:
            if probe and smoke:assert max(v['replay'] for v in logs)<1e-5
            record['loss']+=(-1 if sim else 1)*scale*float(val)
        if mode=='V5':assert min(record['cls_pp'],record['patch_pp'])>100
        if not sim and step<=400:
            for head in (student.cls,student.patch):
                head.v.grad=head.g.grad=None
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
        if step%1000==0 or (smoke and step==200):
            p=out/f'ema{step}.pt'
            torch.save(teacher.net.state_dict(),p.with_suffix('.tmp'))
            p.with_suffix('.tmp').replace(p)
            state=torch.load(p,map_location='cpu',weights_only=True)
            assert all(v.isfinite().all() for v in state.values())
            assert state.keys()==teacher.net.state_dict().keys()
    if smoke:
        if ratios:
            median=float(np.median(ratios))
            assert np.isfinite(median) and median>0
            if sig:scale/=median
            elif median<.06 or median>5:scale*=.55/median
        med,p95=np.percentile(timers,[50,95])
        peak=torch.cuda.max_memory_reserved()/2**30
        assert peak<=14
        result=dict(passed=True,mode=mode,scale=scale,ratios=ratios,seconds=med,p95=p95,wait=float(np.mean(waits)),
            training_hours=[4000*float(t)/3600 for t in (med,p95)],peak_reserved=peak,
            peak_allocated=torch.cuda.max_memory_allocated()/2**30,checks=checks)
        print(result)
        atomic(out/'gate.json',result)
    (out/'done').touch()
if __name__=='__main__':
    mode,pool,n,*cfg=sys.argv[1:]
    train(mode,Path(pool),int(n),json.loads(Path(cfg[0]).read_text()) if cfg else {})
