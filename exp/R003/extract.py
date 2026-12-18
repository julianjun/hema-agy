"""Process each block once per encoder, sharing the disk read across encoders."""
from design import *
from models3 import model,EXTERNAL,encode
from concurrent.futures import ThreadPoolExecutor
import torch,time
from functools import lru_cache
@lru_cache(None)
def pixels(d):return np.load(imgfile(d),'r')
def read_images(d,rows,n):
    x=pixels(d)[rows]
    if x.shape[1]!=n:x=np.stack([cv2.resize(a,(n,n),interpolation=cv2.INTER_CUBIC) for a in x])
    return x
def worker(spec):
    gpu,tasks,models,directory=spec
    os.environ['CUDA_VISIBLE_DEVICES']=str(gpu)
    nets={m:model(m,p) for m,p in models.items()}
    bs=64 if gpu=="0" else 128
    if gpu=="0" and len(models)>1:torch.cuda.set_per_process_memory_fraction(.26)
    for d,part,count in tasks:
        start=time.monotonic()
        df=meta(d)
        ix=np.array_split(df.row.to_numpy(),count)[part]
        saves={m:[] for m in nets}
        with ThreadPoolExecutor(3) as pp:
            for j,x in enumerate(pp.map(lambda k:read_images(d,ix[k:k+bs],224),range(0,len(ix),bs))):
                v=torch.as_tensor(x,device='cuda')
                for m,net in nets.items():
                    a=encode(net,v).cpu().numpy()
                    assert np.isfinite(a).all() and a.std()>0,(d,m,part,j)
                    saves[m].append(a)
        for m,buf in saves.items():
            dest=directory/m
            dest.mkdir(exist_ok=True)
            np.save(dest/f'{d}.{part:02d}.npy',np.concatenate(buf))
        print('extracted',gpu,d,part,len(ix),round(time.monotonic()-start,2),torch.cuda.max_memory_reserved()/2**30,flush=True)
    return True
def run(models,devices,directory=out):
    work=[[] for _ in devices]
    for d in CLS:
        n=len(meta(d))
        parts=len(devices)*max(1,round(n/(len(devices)*12000)))
        for i in range(parts):work[i%len(devices)].append((d,i,parts))
    (directory/'tasks.json').write_text(json.dumps(work))
    if len(devices)==1:worker((devices[0],work[0],models,directory))
    else:
        with ProcessPoolExecutor(len(devices)) as pp:
            list(pp.map(worker,[(g,w,models,directory) for g,w in zip(devices,work)]))
    (directory/'complete').touch()
if __name__=='__main__':run(dict.fromkeys(EXTERNAL),os.environ['CUDA_VISIBLE_DEVICES'].split(','))
