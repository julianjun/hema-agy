"""Lossless per-model pivot for already aggregated E1 strata. No calls to models or datasets."""
from pathlib import Path
import csv,json,os,sys,math
from collections import defaultdict
src=Path(sys.argv[1])
out=Path(os.environ['RH_EXP_DIR'])
def read(name):
    with (src/name).open(newline='') as f:
        return list(csv.DictReader(f))
models=['dino-s','bloom-s','red-s','dino-b','bloom-b','red-b','bloom-518']
rows=read('slices.csv')
totals={(r['task'],r['model'],r['metric']):r for r in read('scores.csv')}
grid={}
checks=defaultdict(list)
for r in rows:
    assert set(r)=={'model','task','label','IoU','target_pixels','pred_pixels','n','mIoU','recall'}
    model=r['model']
    (metric,)=[name for name in ['recall','IoU','mIoU'] if r[name]]
    key=r['task'],r['label'],metric
    assert model in models and 0<=float(r[metric])<=1
    record=grid.setdefault(key,dict(task=key[0],stratum=key[1],metric=metric,n=r['n'],target_pixels=r['target_pixels']))
    assert model not in record and (record['n'],record['target_pixels'])==(r['n'],r['target_pixels'])
    record[model]=r[metric]
    if metric=='IoU':
        record[model+'_pred_pixels']=r['pred_pixels']
        checks[key[0],model,'mIoU'].append((float(r[metric]),1))
    else:
        assert not r['pred_pixels']
        if metric=='recall' and r['label'].startswith('class'):
            checks[key[0],model,'recall'].append((float(r[metric]),int(r['n'])))
assert len(rows)==len(grid)*len(models)
for key,items in checks.items():
    main=totals[key]
    n=sum(a[1] for a in items)
    if key[2]=='recall':assert n==int(main['n'])
    assert math.isclose(sum(v*w for v,w in items)/n,float(main['value']),abs_tol=1e-10)
assert len(checks)==7*9*9
with (out/'spatial-strata.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=['task','stratum','metric','n','target_pixels',*models]+[m+'_pred_pixels' for m in models])
    writer.writeheader()
    for key,record in sorted(grid.items()):
        assert all(m in record for m in models)
        writer.writerow(record)
report={'checks':len(checks),'cells':len(rows),'strata':len(grid)}
(out/'metrics.json').write_text(json.dumps({'overall':report}))
print(report)
