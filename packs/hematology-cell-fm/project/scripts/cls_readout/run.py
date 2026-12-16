"""Entrypoint for one approved experiment under the project ledger."""
import os,time,sys,random,hashlib
from pathlib import Path
start=time.monotonic()
os.umask(0o077)
assert os.environ['RH_EXP_ID'] and os.environ['RH_EXP_DIR']
import torch,numpy as np
from cls_readout.model import Bloom,CFG,digest
from cls_readout.results import Report
from cls_readout import data

def main(job):
    seed=CFG['seed']
    random.seed(seed)
    torch.manual_seed(seed)
    np.random.seed(seed)
    torch.set_num_threads(2)
    assert not CFG['hard_stop']
    print('T036',job,'GPU',os.environ['CUDA_VISIBLE_DEVICES'],'seed',seed,'torch',torch.__version__,'one hour scheduling target only',flush=True)
    rep=Report(start)
    for f in [Path(__file__),*Path(data.__file__).parent.glob('*.py')]:
        rep.log('code',file=f.name,digest=digest(f))
    net=Bloom()
    if job in (1,2,4,5):from cls_readout.classify import run
    elif job in (6,8):from cls_readout.patient import run
    elif job==3:from cls_readout.camera import run
    elif job==7:from cls_readout.probe import run
    else:raise ValueError(job)
    run(net,rep,job)
    rep.finish()
if __name__=='__main__':main(int(sys.argv[1]))
