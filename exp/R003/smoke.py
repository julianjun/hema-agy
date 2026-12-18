import os,sys,subprocess,queue,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
out=Path(os.environ['LAB_RUN_DIR'])
pool=next(Path('runs/R003/E3').glob('*pool*/ready')).parent
def launch(mode):
    gpu=devices.get()
    folder=out/mode
    folder.mkdir()
    print('start',mode,gpu)
    try:
        with (folder/'log.txt').open('w') as file:
            result=subprocess.run([sys.executable,'-Bu','exp/R003/fit3.py',mode,str(pool),'200'],
                env=dict(os.environ,CUDA_VISIBLE_DEVICES=gpu,LAB_RUN_DIR=str(folder)),stdout=file,stderr=subprocess.STDOUT)
        print('exit',mode,gpu,result.returncode)
        return result.returncode
    finally:devices.put(gpu)
if __name__=='__main__':
    devices=queue.Queue()
    for g in os.environ['CUDA_VISIBLE_DEVICES'].split(','):devices.put(g)
    shutil.copytree('exp/R003',out/'source')
    with ThreadPoolExecutor(devices.qsize()) as pp:
        codes=list(pp.map(launch,sys.argv[1:]))
    sys.exit(int(any(codes)))
