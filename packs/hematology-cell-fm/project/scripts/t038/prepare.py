"""Non-scientific preparation only. Do not compute predictions."""
import sys, os
from concurrent.futures import ThreadPoolExecutor,as_completed
from src.t038 import io38 as data
if __name__=='__main__':
    os.umask(0o077)
    with ThreadPoolExecutor(3) as pool:
        jobs={pool.submit(getattr(data,name)):name for name in sys.argv[1:]}
        bad=[]
        for j in as_completed(jobs):
            try:j.result()
            except Exception:
                import traceback
                traceback.print_exc()
                bad.append(jobs[j])
    if bad:raise RuntimeError(bad)
    data.save(data.OUT/'metrics.json',{'overall':{'prepared':len(jobs)}})
