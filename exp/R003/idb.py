from data import *
import torch
import torch.nn.functional as F
from concurrent.futures import ThreadPoolExecutor
from sklearn.model_selection import StratifiedGroupKFold
def load_idb():
    torch.cuda.set_per_process_memory_fraction(.17)
    a=list(csv.reader(open('runs/_dedup/erythrocytesidb/fingerprints.tsv'),delimiter='\t'))
    crops=[r for r in a if r[1]=='1crop' and not r[2].endswith('e0031.jpg')]
    fields=[r for r in a if r[1]=='1fov']
    with zipfile.ZipFile(next((root/'erythrocytesidb/raw').glob('*.zip'))) as z:
        def get(r):return cv2.imdecode(np.frombuffer(z.read(r[2]),np.uint8),1)
        with ThreadPoolExecutor(8) as p:
            orig=list(p.map(get,crops))
            x=[cv2.cvtColor(im,cv2.COLOR_BGR2GRAY) for im in orig]
            y=list(p.map(lambda r:cv2.cvtColor(get(r),cv2.COLOR_BGR2GRAY),fields))
    assert len(x)==625 and len(y)==196
    np.save(out/'IDB.npy',np.stack([cv2.resize(v,(224,224),interpolation=cv2.INTER_CUBIC)[:,:,::-1] for v in orig]))
    def search(ix,d=4,side=80):
        def tiny(im):return cv2.resize(im,(im.shape[1]//d,im.shape[0]//d),interpolation=cv2.INTER_AREA)
        n=side//d
        t=torch.tensor(np.stack([cv2.resize(x[i],(n,n),interpolation=cv2.INTER_AREA) for i in ix]),device='cuda').float()[:,None]
        t=F.normalize((t-t.mean((2,3),keepdim=True)).flatten(1)).view_as(t)
        scores=[];coords=[]
        for j in range(0,len(y),1):
            b=torch.tensor(np.stack([tiny(im) for im in y[j:j+1]]),device='cuda').float()[:,None]-160
            def sums(z):return F.avg_pool2d(z,n,1,divisor_override=1)
            den=(sums(b.square())-sums(b).square()/n**2).clamp_min(20).sqrt()
            v=F.conv2d(b.half(),t.half()).float().div_(den)
            s,c=v.flatten(2).max(-1)
            scores.append(s.cpu().numpy());coords.append(c.cpu().numpy())
            del v
        scores=np.vstack(scores);coords=np.vstack(coords)
        for k,i in enumerate(ix):
            candidates=[]
            for f in scores[:,k].argsort()[-10:]:
                top,left=np.array(divmod(int(coords[f,k]),den.shape[-1]))*d
                sub=y[f][max(0,top-2*d):top+side+2*d,max(0,left-2*d):left+side+2*d]
                z=cv2.resize(x[i],(80,80),interpolation=cv2.INTER_AREA)
                sub=cv2.resize(sub,None,fx=80/side,fy=80/side,interpolation=cv2.INTER_AREA)
                if min(sub.shape)<80:continue
                s=cv2.matchTemplate(sub,z,cv2.TM_CCOEFF_NORMED).max()
                candidates.append((float(s),int(f)))
            yield max(candidates,default=(0,-1))
    if len(sys.argv)>1:
        prev=json.loads(next(Path('runs/R003/E1').glob('*refine/IDB.json')).read_text())
        result=[(r['corr'],next(i for i,f in enumerate(fields) if f[2]==r['group'])) for r in prev]
        scales=[r['side'] for r in prev]
    else:
        result=[(0,-1)]*len(x)
        scales=[0]*len(x)
    print('match',np.percentile([s for s,f in result],[0,10,50,90,100]),sum(s>.9 for s,f in result))
    for side in list(range(175,426,10))+list(range(160,441,20))+[450,480,512,550,600,640,700,740,800,860,900,960,1000,1100,1200]:
        ix=[i for i,(s,f) in enumerate(result) if s<.945 and (side!=567 or len(x[i])==567)]
        if not ix:continue
        for i,pair in zip(ix,search(ix,max(5,side//22),side)):
            if pair>result[i]:scales[i]=side;result[i]=pair
        print(side,np.percentile([s for s,f in result],[0,10,50,90,100]),sum(s>.9 for s,f in result))
    records=[dict(id=r[0],file=r[2],label=Path(r[2]).parent.name,parent=r[5],group=fields[f][2],corr=s,side=side) for r,(s,f),side in zip(crops,result,scales)]
    print('scales',Counter(scales))
    g=[r['group'] for r in records]
    for fold,(_,te) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=319).split(g,[r['label'] for r in records],g)):
        for i in te:records[i]['fold']=fold
        print(fold,Counter(records[i]['label'] for i in te))
    (out/'IDB.json').write_text(json.dumps(records))
    print(len(set(g)),sorted((r['corr'],r['file']) for r in records)[:5])
if __name__=='__main__':
    load_idb()
