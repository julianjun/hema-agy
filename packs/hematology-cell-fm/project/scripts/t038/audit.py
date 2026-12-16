"""Read only the registered score tables and private prediction files; print counts/errors only."""
import csv,sys,json
from pathlib import Path
from collections import Counter
import numpy as np
from sklearn.metrics import f1_score,roc_auc_score,balanced_accuracy_score
def read(f):
    with f.open(newline='') as x:return list(csv.DictReader(x))
def check(output,private):
    rows=read(output/'scores.csv')
    idx={(a['model'],a['task'],a['metric']):float(a['value']) for a in rows}
    n=0;errors=[];seen={}
    if output.name.startswith('EXP-114-'):
        cy=json.loads((private.parent/'data/cyto.json').read_text())
        mapback=np.array([i for i,a in enumerate(cy) if a['hi']>=0])
        assert [cy[i]['hi'] for i in mapback]==list(range(len(mapback)))
    elif output.name.startswith('EXP-115-'):
        cases={}
        for name,key in [('Haemorasis','hm'),('BM-cases','bmmil')]:
            source=json.loads((private.parent/('data/'+key+'.json')).read_text())
            for high in (False,True):
                data=source
                if key=='hm' and high:
                    data=sorted((r for r in source if r['hi']>=0),key=lambda r:r['hi'])
                    assert [r['hi'] for r in data]==list(range(len(data)))
                groups={r['g']:(r['y'],r['s']) for r in data}
                assert all(groups[r['g']]==(r['y'],r['s']) for r in data)
                order=list(groups)
                _,target=np.unique([groups[g][0] for g in order],return_inverse=True)
                cases[name,high]=[(g,int(target[j]),groups[g][1]) for j,g in enumerate(order)]
                if key=='hm':
                    assert len(groups)==344 and max(Counter(r['g'] for r in data).values())==(64 if high else 256)
                else:
                    assert (len(groups),len(data))==(441,24238)
    def verify(key,code,value):
        if not np.isfinite(value):raise ValueError(code)
        errors.append(abs(idx[key+(code,)]-value))
    for m in sorted({a['model'] for a in rows}):
        if output.name.startswith('EXP-114-'):
            tasks={k[1] for k in idx if k[0]==m and k[2]=='ECE' and '.within' not in k[1]}
            assert len(tasks)==12
        elif output.name.startswith('EXP-115-'):tasks={'Haemorasis','BM-cases'}
        else:raise ValueError('Use a classification or MIL directory')
        for t in tasks:
            b=np.load(private/(m+t+'.npz'))
            y=b['y'];p=b['prob'].astype(float)
            assert np.max(np.abs(p.sum(1)-1))<2e-6 and np.isfinite(p).all()
            assert np.array_equal(y,seen.setdefault(t,y)) or t in ('Haemorasis','BM-cases')
            label=p.argmax(1);n+=1
            verify((m,t),'f1',f1_score(y,label,average='macro'))
            verify((m,t),'BA',balanced_accuracy_score(y,label))
            if 'ids' in b:
                assert len(set(b['ids']))==len(y) and len(y) in (69,441)
                # Stored indices refer to first appearance in each cache, not stable case IDs.
                lookup=cases[t,m=='bloom-518']
                mapped=[lookup[int(i)] for i in b['ids']]
                assert all(row[1]==lab for row,lab in zip(mapped,y))
                if t=='Haemorasis':assert all(row[2]=='test' for row in mapped)
                pairs=sorted(mapped)
                assert pairs==seen.setdefault((t,'case_labels'),pairs)
                verify((m,t),'auc',roc_auc_score(y,p,multi_class='ovr',average='macro'))
            else:
                key=t.split('.')[0]+'.'+t.split('.')[1]
                # 518 uses a compact five-class cache, while 224 stores the complete corpus.
                real=mapback[b['index']] if m=='bloom-518' and t.startswith('ace-cyto.') else b['index']
                assert np.array_equal(real,seen.setdefault(key,real))
                if '.heavy.' in t:
                    counts=sorted(Counter(y).values())
                    assert counts[0]==counts[-2] and counts[-1]==16*counts[0]
                hits=label==y
                conf=np.max(p,axis=1)
                bins=np.minimum((conf.astype('float32')*15).astype(int),14)
                val=sum(abs((conf[bins==j]-hits[bins==j]).sum()) for j in range(15))/len(y)
                verify((m,t),'ECE',val)
                verify((m,t),'NLL',-np.log(np.clip(p[np.arange(len(y)),y],1e-30,1)).mean())
                verify((m,t),'Brier',(p**2).sum(1).mean()-2*p[np.arange(len(y)),y].mean()+1)
    print('prediction matrices',n,'verified statistics',len(errors),'maximum difference',max(errors))
    assert max(errors)<1e-5
if __name__=='__main__':
    check(Path(sys.argv[1]),Path(sys.argv[2]))

