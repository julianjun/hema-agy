"""Synthetic-only implementation tests. Cached release metadata checks use no labelled predictions."""
from src.t038 import classify as c, dense as d, ssl
from src.t038.core import *
from collections import Counter
seed()
r=Report('synthetic')
a=np.random.default_rng(42).integers(0,256,(80,224,224,3),dtype='uint8')
z=torch.as_tensor(a[:8],device='cuda').permute(0,3,1,2)
assert (c.hsv(0,1)(z)-z).abs().max()<1e-3
y=np.arange(80)%4;names=list('abcd')
f=torch.randn(80,48,device='cuda')
lr=c.Logistic(f,y,4)
p=lr.prob(c.cbr(f,lr))
c.assess(r,'random','x',names,y,p.argmax(1),np.arange(80)//2)
c.calibrated(r,'random','x',y,p)
c.auroc(y,p)
c.fit_mil(f,torch.arange(80,device='cuda').reshape(-1,2),y[:40],4,np.arange(24),np.arange(24,32),np.arange(32,40))
log('synthetic classifications checked')
d.readmask=lambda k,ii:torch.randint(0,2,(len(ii),224,224),device='cuda',dtype=torch.uint8)
net=backbone('dino-s')
neurons={3:[7,8],11:[0]}
with d.Intervention(net,neurons):
    buf,cls=d.patches(net,a,[6,9,12],None,True)
v=buf[12]
rows=[dict(g=i//2,box=[[.1,.2,.4,.6,2]]) for i in range(len(a))]
heads=d.fit(v,'bm',rows,np.arange(60),['mlp','conv','linear'])
gt=d.readmask('bm',np.arange(20));pr,hm=d.predict(heads['conv'],v,np.arange(60,80),2)
cm=d.counts(gt,pr,2)
d.describe_seg(r,'random','x',cm,None,['a','b'])
d.pib(r,'random','x',cls[:20],v[:20].flatten(1,2).float(),rows[:20],gt)
d.detect(r,'random','x',rows[:20],hm,pr.cpu().numpy(),.3)
log('synthetic dense checks passed')
class Fake:
    job='e5'
    def get(self,k,i):return a[i%80],a[i%80,:,:,0]
views=[ssl.Views(j,Fake())[0] for j in ('F1','F2','F3')]
for i in range(4):assert torch.equal(views[0][i],views[1][i]) and torch.equal(views[1][i],views[2][i])
assert torch.equal(views[1][-1][:,0],views[2][-1][:,0])
for key in ('att','ace','cyto','bm','cam','hm','bmmil','allocate','univali','krd','raabin','ssl1','ssl2'):
    rr=meta(key); im=array(key);assert len(rr)==len(im)
    if key!='cam':
        hi=imgs(key,'bloom-518')
        assert len(hi)==sum(a.get('hi',0)>=0 for a in rr)
    log('count verified',key,len(rr))
for k in ('ace','att','bm','cyto','krd'):
    assert not set(a['px'] for a in meta('single')) & set(a['px'] for a in meta(k))
assert not {a['px'] for a in meta('ace')} & {a['px'] for a in meta('cyto')}
# Original local-only review sheet contains the training fields next to the mask.
# Export only categorical mask previews for the local reviewer.
vis=cv2.imread(str(P/'train-mask-audit.jpg'))[:,280:]
cv2.imwrite(str(P/'mask-only.png'),cv2.resize(vis,(120,840),interpolation=cv2.INTER_NEAREST))
save(OUT/'metrics.json',{'overall':{'release_lengths_checked':13}})

