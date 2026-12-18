"""Frozen donor bank, no identity shortcut, fixed concentration."""
from data import *
import torch,math
from stain import limit,fit
from hema_pretrain.od import nnls,F_normalize
from pool import old,old_pixels
import pandas as pd
DONORS=['D1','Ra','HR','MDS']
P=Path('runs/_audit/protocol')
def keep(d):
    return {t['id']:t for t in csv.DictReader(open(P/f'{d}_groups.tsv'),delimiter='\t') if t['candidate']=='keep'}
def choose(d,s):
    m=keep(d) if (P/f'{d}_groups.tsv').exists() else None
    return [i for i,r in enumerate(old(d)) if r['split']==s and (m is None or r['id'] in m)]
def basis(x):
    return fit(torch.as_tensor(x,device='cuda'))
def donor(d):
    torch.manual_seed(327+DONORS.index(d))
    ids=choose(d,'train')
    assert len(ids)==dict(D1=210,Ra=10172,HR=10865,MDS=17485)[d]
    arr=old_pixels(d)
    rows=[]
    for start in range(0,len(ids),64):
        ii=ids[start:start+64]
        x=arr[ii]
        w,valid=basis(x)
        labs=np.stack([cv2.cvtColor(a,cv2.COLOR_RGB2LAB).mean((0,1)) for a in x])
        od=-np.log(np.maximum(1,x)/255.).mean((1,2))
        rows.extend(np.column_stack([ii,valid.cpu(),labs,od,w.cpu().reshape(-1,6)]))
        if start%2048==0:print(d,start)
    df=pd.DataFrame(rows,columns='row ok L a b odR odG odB w00 w01 w10 w11 w20 w21'.split())
    print(d,df.mean().to_dict())
    df.to_csv(out/f'{d}.csv',index=False)
def transfer(x,w,target,alpha):
    d=-(x.float()/255).clamp_min(1/255).log().flatten(2)
    h=nnls(w,d)
    r=d-w@h
    rev=(w*target.flip(2)).sum((1,2))>(w*target).sum((1,2))
    target=torch.where(rev[:,None,None],target.flip(2),target)
    raw=F_normalize((1-alpha)*w+alpha*target)@h+r
    img=(255*torch.exp(-raw.clamp(0,math.log(255)))).round().byte().reshape_as(x)
    stats=torch.stack([r.norm(dim=(1,2))/d.norm(dim=(1,2)).clamp_min(1e-9),
                       ((raw<0)|(raw>math.log(255))).float().mean((1,2)),
                       (img.float()-x.float()).abs().mean((1,2,3))],1)
    return img,stats
if __name__=='__main__':
    limit()
    for d in DONORS:donor(d)
    (out/'ready').touch()
