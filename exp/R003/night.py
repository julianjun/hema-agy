"""Finite E3 -> E4 graph. Children are registered by lab. No polling or schedule."""
import json,os,subprocess,sys,shutil,queue,traceback
from pathlib import Path
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from panel import stamp,pools,devices,out
from tasks import ROOT,work
TRAIN='BMC,AML-Hehr,MLL23,AML-Matek,Raabin-WBC,Raabin Leukemia,NuClick-WBC,Warty Pig,SSLSeg D1,BCCD,LISC,Aslan BCDD'
gates=next(ROOT.glob('E3/*gates/B0/gate.json')).parents[1]
data=next(ROOT.glob('E3/*pool2/ready')).parent
modes=['B0','V1','V2','V3','V4','V5']
def validate():
    import hashlib
    for f in ['views3.py','fit3.py','loss3.py']:
        assert (gates/'source'/f).read_bytes()==(Path('exp/R003')/f).read_bytes().replace(b'num_workers=6 if smoke else 2',b'num_workers=6'),f
    for m in modes:
        config=json.loads((gates/m/'gate.json').read_text())
        assert config['mode']==m and config['passed'] and config['peak_reserved']<=14
        assert (gates/m/'done').exists()
    assert (data/'ready').exists()
    stamp('gates verified',gates,'draw trace',hashlib.sha256((data/'trace.npy').read_bytes()).hexdigest())
def train():
    validate()
    shutil.copytree('exp/R003',out/'source')
    def run(m,g):
        path=out/m
        path.mkdir()
        args=[sys.executable,'-Bu','exp/R003/fit3.py',m,str(data),'4000',str(gates/m/'gate.json')]
        stamp('train',m,g)
        with (path/'log.txt').open('w') as f:
            result=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,
                    env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(g),LAB_RUN_DIR=str(path)))
        ok=result.returncode==0 and (path/'done').exists() and all((path/f'ema{i}000.pt').exists() for i in range(1,5))
        return ok
    left=deque(modes)
    events=queue.Queue()
    error=[]
    with ThreadPoolExecutor(len(devices)) as tp:
        def launch(g):
            m=left.popleft()
            f=tp.submit(run,m,g)
            f.add_done_callback(lambda fut:events.put((g,m,fut)))
        for g in devices:launch(g)
        for _ in modes:
            g,m,f=events.get()
            try:ok=f.result()
            except Exception:traceback.print_exc();ok=False
            if not ok:error.append(m)
            free=not left
            print('E3_RESULT',json.dumps([m,g,str(out/m),ok,free]),flush=True)
            if not free:launch(g)
    (out/'issues.json').write_text(json.dumps(error))
    sys.exit(int(bool(error)))
def supervise(events):
    args=['./bin/lab','run','R003','E3','--gpu',os.environ['CUDA_VISIBLE_DEVICES'],'--name','main','--data',TRAIN,'--note','按研究员本次加速要求与评测并跑，每卡2个加载进程，统一4000步。','--',sys.executable,'-Bu',__file__]
    try:
        with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as p:
            for line in p.stdout:
                print(line.rstrip(),flush=True)
                if line.startswith('E3_RESULT '):events.put(('train',json.loads(line.split(' ',1)[1])))
        events.put(('exit',p.returncode))
    except Exception:
        traceback.print_exc()
        events.put(('exit',-1))
def release_panel():
    root=next(ROOT.glob('E1/*panel/color.txt')).parent
    meta=json.loads((root/'meta.json').read_text())
    if meta['status']=='running':
        subprocess.run(['/usr/bin/python3','-Bc',"""import os,sys,select
try:fd=os.pidfd_open(int(sys.argv[1]))
except ProcessLookupError:sys.exit(0)
select.select([fd],[],[])
os.close(fd)""",str(meta['supervisor_pid'])],check=True)

def finish_panel():
    release_panel()
    # Reuse only the existing tables and predictions. Run this once, in parallel
    # with the lightest training route, after all panel workers have exited.
    root=next(ROOT.glob('E1/*panel/color.txt')).parent
    if not (root/'complete').exists():
        stamp('incomplete E1 panel',root)
        return 1
    args=['./bin/lab','run','R003','E1','--name','facts','--gpu','1','--data','KU-Optofil,Acevedo PBC,HRLS,CytologIA,MDS-BM,erythrocytesIDB,Elsafty RBCs,BCCD,TXL-PBC,Raabin,AML-Matek,CytoData,WBCBench,BMC,LeukemiaAttri,WBCAtt+,KRD-WBC,BBBC041Seg,BM-Cells49,SSLSeg',
        '--note','只整理本轮表、绘制统计图、生成样本图册，合并已落盘 E2 数据。','--',sys.executable,'-Bu','exp/R003/finish.py']
    return subprocess.run(args).returncode

def schedule():
    validate()
    shutil.copytree('exp/R003',out/'source')
    p=pools()
    tp=ThreadPoolExecutor(2)
    events=queue.Queue()
    training=True
    pending=0
    tp.submit(supervise,events)
    facts=tp.submit(finish_panel)
    idle=set();done=set();issues=[];models={};todo=deque()
    zero=next(ROOT.glob('E4/*dev0/scores.json'))
    score0=json.loads(zero.read_text())['score']
    def enqueue(m,task,path,priority=False):
        (todo.appendleft if priority else todo.append)((m,task,str(path) if path else None))
    def assess(m,ck):
        for task in ['extract','white','red','BM49','BBBC']:enqueue(m,task,ck)
    def update():
        status=dict(trained=models,done=sorted(done),issues=issues,remaining=len(todo)+pending,training=training)
        t=out/'progress.tmp'
        t.write_text(json.dumps(status,indent=2))
        t.replace(out/'progress.json')
    def launch(g,m,t,ck):
        nonlocal pending
        stamp('evaluation',g,m,t)
        f=p[g].submit(work,m,t,str(out),str(out),str(out/m/'extract'),ck)
        f.add_done_callback(lambda f:events.put(('eval',(g,m,t,ck,f))))
        pending+=1
    def after(m,t,ck):
        done.add((m,t))
        if t=='extract':
            enqueue(m,'classification',ck,True)
            enqueue(m,'attributes',ck)
        if t=='classification':
            for d in ['Ace8','KU','EC']:enqueue(m,'shift_'+d,ck)
        if t=='white':
            enqueue(m,'geometry',ck)
            enqueue(m,'shift_WB',ck)
        if t=='red':enqueue(m,'shift_ES',ck)
        if t.startswith('dev_') and all((m,'dev_'+str(i)) in done for i in range(1,5)):
            scores=[score0]+[json.loads((out/m/f'dev_{i}'/'scores.json').read_text())['score'] for i in range(1,5)]
            best=max(range(5),key=scores.__getitem__)
            extra=best<4 and scores[best]-scores[-1]>.02
            (out/m/'selection.json').write_text(json.dumps(dict(scores=scores,best=1000*best,extra=extra,main=4000,zero_reference='DINOv2')))
            if extra and best:assess(m+'-best',Path(models[m])/f'ema{best}000.pt')
    while training or pending or todo:
        while idle and todo:
            launch(idle.pop(),*todo.popleft())
        if not training and not pending:
            if todo:issues.append(['unscheduled',list(todo)])
            break
        event,payload=events.get()
        if event=='exit':
            training=False
            if payload:issues.append(['trainer',payload])
            if len(models)!=6:issues.append(['missing',sorted(set(modes)-set(models))])
        elif event=='train':
            m,g,path,ok,free=payload
            if free:
                release_panel()
                idle.add(g)
            if ok:
                models[m]=path
                if len(models)==1:enqueue('DINOv2','devred_0',None)
                assess(m,Path(path)/'ema4000.pt')
                for i in range(1,5):
                    for kind in ('dev_','devred_'):enqueue(m,kind+str(i),Path(path)/f'ema{i}000.pt')
            else:issues.append([m,'training'])
        else:
            g,m,t,ck,f=payload
            pending-=1;idle.add(g)
            try:ok=f.result()
            except Exception:traceback.print_exc();ok=False
            stamp('evaluated',g,m,t,ok)
            if ok:after(m,t,ck)
            else:issues.append([m,t])
        update()
    for worker in p.values():worker.shutdown()
    tp.shutdown()
    update()
    stamp('evaluation finished',issues,'initial panel report exit',facts.result())
    if not issues:
        (out/'evaluated').touch()
        if subprocess.run([sys.executable,'-Bu','exp/R003/finish.py',str(out)]).returncode:
            issues.append(['report',str(out)])
        else:
            (out/'complete').touch()
            subprocess.run(['./bin/lab','check','R003'])
    update()
    stamp('finished',issues)
    sys.exit(int(bool(issues)))
if __name__=='__main__':
    if os.environ['LAB_EXP']=='E3':train()
    elif os.environ['LAB_EXP']=='E4':schedule()
