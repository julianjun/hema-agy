"""One lab run per approved card, one independent process per model."""
import os,sys,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def launch(mode,gpu,pool,od,gate=None):
    folder=Path(os.environ['LAB_RUN_DIR'])/mode
    folder.mkdir()
    print('launch',mode,gpu,folder)
    args=[sys.executable,'-Bu','exp/R002/train.py',mode,pool,od]
    args+=['4000',gate] if gate else ['200']
    with (folder/'log.txt').open('w') as file:
        result=subprocess.run(args,env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),LAB_RUN_DIR=str(folder)),stdout=file,stderr=subprocess.STDOUT)
    print('exit',mode,gpu,result.returncode)
    return result.returncode

if __name__=='__main__':
    with ThreadPoolExecutor(2) as pp:
        jobs=[pp.submit(launch,m,i,*sys.argv[1:]) for i,m in enumerate(['B0','M1'])]
    sys.exit(int(any(j.result() for j in jobs)))
