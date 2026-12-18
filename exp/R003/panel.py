"""One finite set of approved E1 and E2 tasks. Event-driven, no timers."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor,wait,FIRST_COMPLETED
from multiprocessing.connection import Listener,Client
from multiprocessing import get_context
import subprocess,sys,os,datetime,tempfile,traceback,json,shutil
from tasks import work,init,ROOT
out=Path(os.environ['LAB_RUN_DIR'])
features=next(ROOT.glob('E1/*freezecls/locked')).parent
devices=list(map(int,os.environ['CUDA_VISIBLE_DEVICES'].split(',')))
def stamp(*args):print(datetime.datetime.now().isoformat(timespec='seconds'),*args,flush=True)
def pools():
    return {g:ProcessPoolExecutor(1,mp_context=get_context('spawn'),initializer=init,initargs=(g,)) for g in devices}
def participant(pipe):
    pool=pools()
    def relay(g):
        with Client(pipe,family='AF_UNIX') as c:
            c.send((g,str(out)))
            for job in iter(c.recv,None):
                stamp('start',g,*job[:2])
                ok=pool[g].submit(work,*job).result()
                stamp('return',g,*job[:2],ok)
                c.send(ok)
    with ThreadPoolExecutor(len(devices)) as tp:list(tp.map(relay,devices))
    for p in pool.values():p.shutdown()
    if not (out/'complete').exists():sys.exit(1)
def dispatch(c,job):
    c.send(job)
    return c.recv()
def schedule():
    from collections import deque
    pool=pools()
    gpu=set(devices)
    pending={};bad=[];done=set()
    names='DINOv2 BloomS DINOv3 RedDino BloomB MAE ResNet50'.split()
    assert (features/'complete').exists()
    shutil.copytree('exp/R003',out/'source')
    tmp=tempfile.TemporaryDirectory(dir='/tmp')
    pipe=str(Path(tmp.name)/'handoff')
    listener=Listener(pipe,family='AF_UNIX',backlog=8)
    listener._listener._socket.settimeout(180)
    cmd=['./bin/lab','run','R003','E2','--gpu',os.environ['CUDA_VISIBLE_DEVICES'],'--name','panel','--data','Acevedo PBC,KU-Optofil,WBCAtt+,Elsafty RBCs,SSLSeg D1,Raabin-WBC,HRLS,MDS-BM,CytologIA,CytoData','--note','六来源同类诊断含协议中的 CytologIA 与 CytoData。复用 E1 干净头。','--',sys.executable,'-Bu',__file__,pipe]
    proc=subprocess.Popen(cmd)
    connections={}
    for _ in devices:
        c=listener.accept()
        g,dest=c.recv()
        connections[g]=c
    color=Path(dest)
    (out/'color.txt').write_text(dest)
    tp=ThreadPoolExecutor(len(devices))
    # Ready tasks precede dependent shifts. Start examples of each type early.
    todo=deque()
    for m in names[:1]:
        for task in ('classification','white','red','BBBC','BM49'):todo.append((m,task))
    for task in ('classification','white','red','BM49','BBBC'):
        for m in names[1:]:todo.append((m,task))
    def finish(g,m,t,ok):
        gpu.add(g)
        stamp('finished',g,m,t,ok)
        if not ok:bad.append((m,t))
        else:
            done.add((m,t))
            if t=='classification':
                todo.extend((m,k) for k in ['shift_KU','shift_EC'])
                if m==names[0]:todo.extendleft([(m,'attributes'),(m,'shift_Ace8')])
                else:todo.extend([(m,'attributes'),(m,'shift_Ace8')])
            if t=='white':
                if m==names[0]:todo.extendleft([(m,'shift_WB'),(m,'geometry')])
                else:todo.extend([(m,'geometry'),(m,'shift_WB')])
            if t=='red':
                (todo.appendleft if m==names[0] else todo.append)((m,'shift_ES'))
        (out/'progress.json').write_text(json.dumps(dict(completed=sorted(done),errors=bad,remaining=len(todo)+len(pending)),indent=2))
    try:
        while todo or pending:
            while todo and gpu:
                g=min(gpu);gpu.remove(g)
                m,t=todo.popleft()
                e2=t.startswith('shift') or t=='attributes'
                job=(m,t,str(color if e2 else out),str(out),str(features))
                stamp('start',g,m,t)
                f=tp.submit(dispatch,connections[g],job) if e2 else pool[g].submit(work,*job)
                pending[f]=(g,m,t)
            for f in wait(pending,return_when=FIRST_COMPLETED).done:
                g,m,t=pending.pop(f)
                try:ok=f.result()
                except Exception:traceback.print_exc();ok=False
                finish(g,m,t,ok)
        if len(done)==12*len(names) and not bad:
            for folder in (out,color):(folder/'complete').touch()
    finally:
        for c in connections.values():
            try:c.send(None);c.close()
            except OSError:pass
        listener.close();tp.shutdown()
        for p in pool.values():p.shutdown()
        code=proc.wait()
        tmp.cleanup()
    stamp('panel',len(done),bad,code)
    sys.exit(int(bool(code or bad)))
if __name__=='__main__':
    if os.environ['LAB_EXP']=='E2':participant(sys.argv[1])
    else:schedule()
