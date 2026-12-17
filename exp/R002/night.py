"""Finite R002 dependency graph. No polling, services or subsequent rounds."""
import os,sys,subprocess,json,datetime,tempfile,queue,traceback,shutil
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from group import launch
out=Path(os.environ['LAB_RUN_DIR'])
root=Path('exp/R002')
pool,od,old=map(Path,sys.argv[1:4])
first={'B0':0,'M1':1,'M2':2,'M3':3}
cards={'E1':['B0','M1'],'E2':['M2'],'E3':['M3','M4']}
def log(*args):
    print(datetime.datetime.now().isoformat(timespec='seconds'),*args,flush=True)
def card(config):
    name=os.environ['LAB_EXP']
    def run(m):
        if m=='M4':
            with open(config['fifo']) as f:g=int(f.readline())
        else:g=first[m]
        rc=1
        try:rc=launch(m,g,str(pool),str(od),config['gates'][m])
        finally:print('RETURN',json.dumps([m,g,rc,str(out/m)]),flush=True)
        return rc
    with ThreadPoolExecutor(2) as pp:
        futures=[pp.submit(run,m) for m in cards[name] if m in config['gates']]
    sys.exit(int(any(j.result() for j in futures)))

def supervise(name,config,events):
    cmd=['./bin/lab','run','R002',name,'--gpu',{'E1':'0,1','E2':'2','E3':'0,1,2,3'}[name],
         '--name','main','--data',os.environ['TRAIN_SOURCES'],'--note','终版全轮统一13源，独立验收后从初始权重跑4000步，M4动态接第一张空卡',
         '--',sys.executable,'-Bu',str(root/'night.py'),str(pool),str(od),str(old),str(out/'config.json')]
    got=set()
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True) as process:
        for line in process.stdout:
            log(name,line.strip())
            if line.startswith('RETURN '):
                data=json.loads(line[7:])
                got.add(data[0])
                events.put(('returned',data))
    events.put(('exit',(name,process.returncode,got)))

def evaluation(gpu,job):
    m,task,ck=job
    dest=out/m/task
    dest.mkdir(parents=True,exist_ok=True)
    command=[sys.executable,'-Bu',str(root/'exam.py'),task.split('_')[0],m,str(ck),str(pool)]
    log('start exam',gpu,m,task)
    with (dest/'log.txt').open('w') as file:
        result=subprocess.run(command,stdout=file,stderr=subprocess.STDOUT,
                 env=dict(os.environ,CUDA_VISIBLE_DEVICES='' if gpu is None else str(gpu),LAB_RUN_DIR=str(dest)))
    if result.returncode or not (dest/'complete').exists():
        raise RuntimeError(str(dest/'log.txt'))
    log('end exam',gpu,m,task)

def schedule():
    from collections import deque
    gates={}
    for g in map(Path,sys.argv[4:]):
        v=json.loads(g.read_text())
        if v['passed']:gates[v['mode']]=str(g)
    assert set(gates)==set(first)|{'M4'}
    fifo=tempfile.mkdtemp(prefix='r002-')
    pipe=Path(fifo)/'handoff'
    os.mkfifo(pipe,0o600)
    fd=os.open(pipe,os.O_RDWR|os.O_NONBLOCK)
    config=dict(gates=gates,fifo=str(pipe),pool=str(pool),od=str(od),old=str(old))
    (out/'config.json').write_text(json.dumps(config,indent=2))
    shutil.copytree(root,out/'source',ignore=shutil.ignore_patterns('__pycache__'))
    events=queue.Queue()
    queue_gpu=deque()
    idle=set()
    running=set()
    pending=set(cards)
    returned=set()
    issues=[]
    m4=None
    trained={}
    devs={}
    for m in ('DINOv2','DINOv3','RedDino','BloomS'):
        src=old/m/'extra'
        if (src/'complete').exists():
            (out/m).mkdir()
            (out/m/'extra').symlink_to(src.resolve(),target_is_directory=True)
        else:queue_gpu.append((m,'extra','-'))
    queue_gpu.append(('DINOv2','dev_0','-'))
    def enqueue(m,folder,main=True):
        ck=folder/'ema4000.pt' if main else folder
        # Send long evaluations early. CPU fits start as soon as embeddings land.
        queue_gpu.appendleft((m,'dense',ck))
        queue_gpu.appendleft((m,'extract',ck))
        if main:
            for step in range(1000,4001,1000):
                queue_gpu.append((m,'dev_'+str(step),folder/f'ema{step}.pt'))
        for task in ('shiftWB','shiftKU','shiftAce','hue','extra'):
            queue_gpu.append((m,task,ck))
    def finish_model(m,g,rc,folder):
        nonlocal m4
        returned.add(m)
        if not rc and (Path(folder)/'done').exists():
            trained[m]=Path(folder)
            enqueue(m,Path(folder))
        else:issues.append(('train',m,rc))
        if m4 is None and 'M4' not in returned:
            m4=g
            os.write(fd,f'{g}\n'.encode())
            log('handoff to M4',g)
        else:idle.add(g)
    def submit(pp,g,job):
        running.add(job)
        f=pp.submit(evaluation,g,job)
        f.add_done_callback(lambda f:events.put(('exam',(g,job,f.exception()))))
    with ThreadPoolExecutor(12) as pp:
        for name in cards:
            f=pp.submit(supervise,name,config,events)
            def fail(f,name=name):
                if f.exception():events.put(('exit',(name,-1,set())))
            f.add_done_callback(fail)
        # Every event is an exit from one of a finite number of tasks.
        while pending or running or queue_gpu:
            while idle and queue_gpu:
                submit(pp,idle.pop(),queue_gpu.popleft())
            if not pending and not running:
                if queue_gpu:issues.append(('unscheduled',str(queue_gpu)))
                break
            kind,item=events.get()
            if kind=='returned':finish_model(*item)
            elif kind=='exit':
                name,rc,got=item
                pending.remove(name)
                if rc:issues.append((name,rc))
                for m in reversed(cards[name]):
                    if m not in got and m not in returned:
                        if m=='M4':
                            returned.add(m)
                            if m4 is not None:idle.add(m4)
                        else:finish_model(m,first[m],1,'')
            else:
                gpu,job,error=item
                m,task,ck=job
                running.remove(job)
                if gpu is not None:idle.add(gpu)
                if error:
                    log('failed',job,error)
                    issues.append((m,task,str(error)))
                elif task=='extract':submit(pp,None,(m,'cpu',ck))
                elif task.startswith('dev_'):
                    step=int(task.split('_')[1])
                    devs[m,step]=json.loads((out/m/task/'val.json').read_text())['score']
                    for model,folder in list(trained.items()):
                        vals=[devs.get(('DINOv2',0))]+[devs.get((model,s)) for s in range(1000,4001,1000)]
                        if None in vals or (out/model/'selection.json').exists():continue
                        best=max(range(5),key=vals.__getitem__)
                        extra=best<4 and vals[best]-vals[-1]>.02
                        (out/model/'selection.json').write_text(json.dumps(dict(scores=vals,best=best*1000,extra=extra)))
                        if extra and best:enqueue(model+'-best',folder/f'ema{best*1000}.pt',False)
                        # Step zero uses the DINOv2 external reference and supplemental probes.
    os.close(fd)
    pipe.unlink()
    Path(fifo).rmdir()
    (out/'status.json').write_text(json.dumps(dict(trained={k:str(v) for k,v in trained.items()},issues=issues),indent=2))
    log('finished',issues)
    return int(bool(issues))
if __name__=='__main__':
    if os.environ['LAB_EXP']=='E4':sys.exit(schedule())
    else:card(json.loads(Path(sys.argv[4]).read_text()))
