from common import *
src=next(R.glob('E3/*-probes'))
count=0
for file in sorted(src.glob('*.csv')):
    task=file.stem
    if task.endswith('manifest'):continue
    data=list(csv.DictReader(file.open()))
    keys=set()
    if task in ['six','devices']:
        man=list(csv.DictReader((src/f'{task}_manifest.csv').open()))
        seen={}
        for a in man:
            r=meta(a['dataset'])[int(a['index'])]
            key=(a['dataset'] if task=='six' else '',r['parent'])
            assert seen.setdefault(key,a['split'])==a['split']
    for row in data:
        tag=row['task']+'__'+row['view']
        info=json.loads((src/'raw'/(tag+'.json')).read_text())
        with gzip.open(src/'raw'/(tag+'.csv.gz'),'rt') as f:samples=list(csv.DictReader(f))
        y=np.array([int(r['label']) for r in samples]);p=np.array([int(r['pred']) for r in samples])
        assert len(y)==int(row['n'])==len(set(r['index'] for r in samples))
        assert abs((p==y).mean()-float(row['accuracy']))<1e-8
        assert np.array_equal(confusion_matrix(y,p,labels=np.arange(len(info['labels']))),info['confusion'])
        count+=len(y)
        if row['view']=='clean':
            order=np.argsort([float(r['loss']) for r in samples])
            for label,j in [('best',order[:16]),('worst',order[::-1][:16])]:
                pics=[]
                for i in j:
                    idx=int(samples[i]['index'])
                    if task in ['six','devices']:d=man[idx]['dataset'];k=int(man[idx]['index'])
                    else:d=task;k=idx
                    pics.append((imgs(d)[k],f'{idx} {y[i]}>{p[i]}'))
                grid(out/f'{tag}_{label}.png',list(batches(pics,4)))
    print('checked',task,len(data),count)
