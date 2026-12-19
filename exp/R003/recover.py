"""Finish only the missing, post-lock Elsafty trajectories. Keep prior outputs read-only."""
import os,sys,json,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
from tasks import init
from multiprocessing import Queue
OUT=Path(os.environ['LAB_RUN_DIR'])
OLD=Path(sys.argv[1]).resolve()
GPU=Queue()
def setup():
    init(GPU.get())
def repair(job):
    import torch
    from dev import dev
    from models3 import model
    name,i,weight,cache=job
    torch.cuda.reset_peak_memory_stats()
    tic=time.monotonic()
    path=OUT/name/f'devred_{i}'
    print('begin',name,i,os.environ['CUDA_VISIBLE_DEVICES'],cache)
    dev(name,model(name,weight),path,red=True,cache=cache)
    stats=dict(peak_GiB=torch.cuda.max_memory_reserved()/2**30,elapsed=time.monotonic()-tic,
               checkpoint=str(weight),feature_cache=str(cache))
    (path/'resource.json').write_text(json.dumps(stats))
    (path/'passed').touch()
    return name,i,stats
def main():
    previous=json.loads((OLD/'progress.json').read_text())
    failed={tuple(s) for s in previous['issues']}
    trained=previous['trained']
    assert set(trained)=={'B0','V1','V2','V3','V4','V5'}
    assert failed=={(m,f'devred_{i}') for m in trained for i in range(1,5)}|{('DINOv2','devred_0')}
    jobs=[]
    for m in [*trained,'DINOv2']:
        (OUT/m).mkdir()
        for p in (OLD/m).iterdir():
            if not p.name.startswith('devred_'):(OUT/m/p.name).symlink_to(p)
    for p in OLD.glob('*-best'):(OUT/p.name).symlink_to(p)
    for m,t in sorted(failed):
        i=int(t[-1])
        ck=Path(trained[m])/f'ema{i}000.pt' if i else None
        if ck:assert ck.exists() and (ck.parent/'done').exists()
        cache=None
        if i==0:cache=next(Path('runs/R003/E1').glob('*freezecls/complete')).parent/m
        elif i==4:cache=OLD/m/'extract'/m
        elif (OLD/f'{m}-best').exists() and json.loads((OLD/m/'selection.json').read_text())['best']==i*1000:
            cache=OLD/f'{m}-best'/'extract'/f'{m}-best'
        if cache:assert list(cache.glob('EC.*.npy')),cache
        jobs.append((m,i,ck,cache))
    devices=os.environ['CUDA_VISIBLE_DEVICES'].split(',')
    for g in devices:GPU.put(g)
    jobs.sort(key=lambda j:j[3] is not None)
    with ProcessPoolExecutor(len(devices),initializer=setup) as pool:
        futs=[pool.submit(repair,job) for job in jobs]
        for f in as_completed(futs):
            m,i,stats=f.result()
            print('completed',m,i,stats)
            previous['done'].append([m,f'devred_{i}'])
    previous.update(issues=[],recovered_from=str(OLD))
    (OUT/'progress.json').write_text(json.dumps(previous,indent=2))
    (OUT/'evaluated').touch()
if __name__=='__main__':main()
