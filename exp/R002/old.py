import os,sys,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def job(gpu,models):
    errors=[]
    for m in models:
        dest=Path(os.environ['LAB_RUN_DIR'])/m/'extra'
        dest.mkdir(parents=True)
        print('extra',m,gpu)
        with (dest/'log.txt').open('w') as file:
            res=subprocess.run([sys.executable,'-Bu','exp/R002/exam.py','extra',m,'-',sys.argv[1]],
                env=dict(os.environ,LAB_RUN_DIR=str(dest),CUDA_VISIBLE_DEVICES=str(gpu)),stdout=file,stderr=subprocess.STDOUT)
        print('exit',m,res.returncode)
        if res.returncode:errors.append(m)
    return errors
if __name__=='__main__':
    with ThreadPoolExecutor(2) as pp:
        jobs=[pp.submit(job,i,ms) for i,ms in enumerate([['DINOv2','DINOv3'],['BloomS','RedDino']])]
    assert not [e for j in jobs for e in j.result()]
