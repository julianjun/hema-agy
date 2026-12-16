"""A single approved item per ledger command. Private examples and checkpoints remain local."""
import argparse,sys
from src.t038 import classify as c, dense as d
from src.t038.core import *

def main(job):
    seed()
    assert torch.cuda.device_count()==1
    log(job,torch.cuda.get_device_name(),torch.__version__,os.environ['RH_EXP_ID'])
    r=Report(job)
    names=MODELS if job in ('e2','e3') else SCALED
    if job in ('e4','e5'):
        from src.t038.ssl import continuation
        continuation(r)
    else:
        for m in names:
            seed()
            net=backbone(m)
            r.weights[m]=net._src
            if job=='e1':
                for k in ('bm','att','krd'):
                    d.runprobe(r,m,net,k,allheads=True,full=True)
                    gc.collect();torch.cuda.empty_cache()
            else:
                {'e2':c.colour,'e3':d.mechanism,'e6a':c.cross,'e6b':c.mil}[job](r,m,net)
            r.flush()
            del net;gc.collect();torch.cuda.empty_cache()
    r.finish()
    # This postprocessing reads only aggregated rows; no sample IDs or source images.
    from tables import parse,plot
    try:
        number=int(os.environ['RH_EXP_ID'].split('-')[1])
        panel,columns,pairs=parse(OUT,number)
        save(OUT/'display.json',panel)
        plot(OUT/'paired.png',number,panel,columns,pairs)
    except Exception as exc:
        log('table validation requires manual review',str(exc))

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument('job',choices=['e1','e2','e3','e4','e5','e6a','e6b'])
    main(p.parse_args().job)

