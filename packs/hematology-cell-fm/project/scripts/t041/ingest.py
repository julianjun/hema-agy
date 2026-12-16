"""Only release inventory, no models, no metrics derived from predictions."""
from src.t041.common import *
import sys,importlib,traceback
from concurrent.futures import as_completed
if __name__=='__main__':
    module=importlib.import_module('src.t041.'+sys.argv[1])
    errors=[];metrics={}
    with ThreadPoolExecutor(int(sys.argv[2])) as pool:
        jobs={pool.submit(getattr(module,name)):name for name in sys.argv[3:]}
        for j in as_completed(jobs):
            try:metrics[jobs[j]]=j.result()
            except Exception:
                traceback.print_exc();errors.append(jobs[j])
    if errors:raise RuntimeError(errors)
    save(OUT/'metrics.json',dict(overall=metrics))
