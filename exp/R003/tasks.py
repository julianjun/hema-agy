"""Shared assessment units. Each process owns one visible GPU and one model at a time."""
import os,sys,time,traceback,json,gc
from pathlib import Path
from functools import lru_cache
from contextlib import redirect_stdout,redirect_stderr
ROOT=Path('runs/R003')
@lru_cache(1)
def getnet(m,ck):
    from models3 import model
    return model(m.split("-")[0],ck)
def init(g):
    os.environ['CUDA_VISIBLE_DEVICES']=str(g)
    import torch
    torch.set_num_threads(1)
    torch.cuda.set_per_process_memory_fraction(.56)
def work(m,task,dest,base,features,ck=None):
    path=Path(dest)/m/task
    path.mkdir(exist_ok=True,parents=True)
    folder=Path(base)/m
    fx=Path(features)/m
    if (path/'passed').exists():return True
    with (path/'log.txt').open('a',buffering=1) as log,redirect_stdout(log),redirect_stderr(log):
        try:
            import torch
            from models3 import NEW
            import class3,diagnostic,dense3,shift,colorseg,dev,extract
            tic=time.monotonic()
            print('start',m,task,ck)
            if task=='classification':
                class3.classify(fx,path,class3.INTRA+[t for t in class3.CROSS if t!="C12"] if m.endswith("-best") else None)
            elif task=='attributes':
                diagnostic.attributes(fx,path,m not in NEW)
            elif task=='extract':
                gpu=os.environ['CUDA_VISIBLE_DEVICES']
                getnet.cache_clear()
                extract.run({m:ck},[gpu],path)
            else:
                extra=m.endswith('-best')
                net=getnet(m,ck)
                m=m.split("-")[0]
                if task in ('red','white','BM49','BBBC'):
                    dense3.run_dense(m,net,path,task,extra=extra)
                elif task=='geometry':
                    for d in ['WB','KRD']:diagnostic.probe(m,net,d,folder/'white',path/d)
                elif task.startswith('shift_'):
                    d=task.split('_')[1]
                    if d in ('WB','ES'):
                        colorseg.batch_seg(m,net,d,folder/('white' if d=='WB' else 'red'),path)
                    else:shift.batch_cls(m,net,d,fx,folder/'classification',path)
                elif task.startswith('dev'):
                    dev.dev(m,net,path,task.startswith('devred'))
                else:raise ValueError(task)
            print('done',m,task,time.monotonic()-tic,torch.cuda.max_memory_reserved()/2**30)
            (path/'passed').touch()
            return True
        except Exception:
            traceback.print_exc()
            return False
        finally:
            gc.collect()
            torch.cuda.empty_cache()
