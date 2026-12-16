"""Re-evaluate the recorded patch score locations on the same masks, independently of the CUDA code."""
import csv,json,sys
from pathlib import Path
import numpy as np

root,private=map(Path,sys.argv[1:])
assert root.name.startswith('EXP-116-') and private.name=='EXP-116'
cache=private.parent/'data'
with (root/'scores.csv').open() as f:
    records=list(csv.DictReader(f))
idx={(row['model'],row['task'],row['metric']):row for row in records}
assert len(idx)==len(records)
models={key[0] for key in idx if key[1]=='calibration'}
checks=[]
def compare(model,task,key,val):
    checks.append(abs(float(idx[model,task,key]['value'])-float(val)))
for key,n in [('bm',509),('att',2000)]:
    meta=json.loads((cache/(key+'.json')).read_text())
    ids=np.flatnonzero([r['s']=='test' for r in meta])
    if key=='att':
        rng=np.random.default_rng(42)
        cal=rng.choice(np.flatnonzero([r['s']=='val' for r in meta]),500,False)
        ids=np.sort(rng.choice(ids,n,False))
        assert not np.intersect1d(ids,cal).size
    masks=np.load(cache/(key+'-mask.npy'),mmap_mode='r')[ids]
    valid=(masks==1)|(masks==2) if key=='att' else masks==1
    if key=='att':
        col=valid.any(1);row=valid.any(2)
        xmin=col.argmax(1);xmax=223-col[:,::-1].argmax(1)
        ymin=row.argmax(1);ymax=223-row[:,::-1].argmax(1)
    for m in sorted(models):
        details=idx[m,'calibration','max_median']
        changed=int(details['neurons'])>0
        assert changed==(float(details['value'])>3 and int(details['count'])>0)
        if changed:
            assert int(details['neurons'])==100
            for metric in (['mIoU','recall','centerAP'] if key=='bm' else ['mIoU']):
                assert (m+'_shift',key+'.12.linear',metric) in idx
        for name in ([m,m+'_shift'] if changed else [m]):
            f=np.load(private/(name+key+'.npz'))
            assert np.array_equal(f['indices'],ids)
            values,norm=f['scores'],f['norm']
            assert values.shape==(n,256) and np.isfinite(values).all() and np.isfinite(norm).all()
            y,x=np.divmod(values.argmax(1),16)
            x=14*x+7;y=14*y+7
            compare(name,key,'inmask',valid[np.arange(n),y,x].mean())
            compare(name,key,'fg_area',valid.mean())
            if key=='bm':
                inbox=[any(l*224<=u+.5<=r*224 and t*224<=v+.5<=b*224 for l,t,r,b,_ in meta[i]['box']) for i,u,v in zip(ids,x,y)]
            else:
                inbox=(x>=xmin)&(x<=xmax)&(y>=ymin)&(y<=ymax)
            compare(name,key,'pib',np.mean(inbox))
            compare(name,key+'.raw','150_rate',(norm>150).mean())
            compare(name,key+'.raw','relative_rate',(norm>norm.mean()+3*norm.std(ddof=1)).mean())
            for rank in ('rank','patchrank'):
                item=idx[name,key,rank]
                assert 1<=float(item['value'])<=float(item['rank_limit'])+1e-5
print('models',len(models),'checked statistics',len(checks),'max abs error',max(checks))
assert len(models)==6 and max(checks)<1e-6
