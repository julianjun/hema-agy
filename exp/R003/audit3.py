"""Read-only reconciliation against the locked E1 task keys and test rows."""
from concurrent.futures import ThreadPoolExecutor
import json
import numpy as np
import pandas as pd
from collect3 import R, NEW, panel
from class3 import cm_score
from dense3 import stats, meta
from design import CROSS, subset, split


def audit_tests(root):
    reference = panel / 'DINOv2'
    specs = pd.read_csv(reference / 'classification/summary.csv')
    seg = {p.parent.name: p.relative_to(reference) for group in ['white', 'red', 'BBBC', 'BM49']
           for p in (reference / group).glob('*/summary.csv')}
    assert len(seg) == 10 and len(specs) == 438
    keys = ['task', 'mode', 'head', 'n', 'k']

    def compare(a, b, columns):
        assert not a.duplicated(columns).any()
        assert sorted(map(tuple, a[columns].values)) == sorted(map(tuple, b[columns].values))

    def check(m):
        folder = root / m
        extra = m.endswith('-best')
        c = folder / 'classification'
        expected = specs[specs.task != 'C12'] if extra else specs
        summary = pd.read_csv(c / 'summary.csv')
        compare(summary, expected, keys)
        for t, rows in summary.groupby('task'):
            ref = pd.read_csv(reference / 'classification' / t /
                              ('zero_linear.csv.gz' if t in CROSS else 'full_linear.csv.gz'),
                              usecols=['ix','y'])
            assert ref.ix.is_unique
            for r in rows.itertuples():
                f = pd.read_csv(c / t / f'{r.mode}_{r.head}.csv.gz',usecols=['ix','y','pred'])
                assert len(f) == r.n and f[['ix','y']].equals(ref)
                _, recall, f1 = cm_score(f.y.to_numpy(), f.pred.to_numpy(), r.k)
                assert abs(f1.mean()-r.macro)<1e-8 and abs(recall.mean()-r.ba)<1e-8
        dense_n = dense_files = 0
        for t, rel in seg.items():
            if extra and t=='S4':
                assert not (folder / rel).exists()
                continue
            p = folder / rel
            s = pd.read_csv(p)
            compare(s, pd.read_csv(reference / rel), ['task','mode','group','n','k'])
            test = s[s.group=='all']
            main = 'zero_linear' if t.startswith('S') else 'full_linear'
            ix = pd.read_csv((reference / rel).parent / f'{main}.csv.gz',usecols=['ix']).ix
            assert ix.is_unique
            with np.load(p.parent / 'counts.npz') as counts:
                for r in test.itertuples():
                    v = pd.read_csv(p.parent / f'{r.mode}.csv.gz',usecols=['ix']).ix
                    cm = counts[r.mode]
                    assert v.equals(ix) and len(v)==r.n==len(cm)
                    scores = stats(cm.sum(0).reshape(r.k,r.k))
                    assert abs(scores['fg']-r.fg)<1e-8 and abs(scores['miou']-r.miou)<1e-8
            dense_files += len(test)
            dense_n += test.n.sum()
        return dict(model=m,classification=len(summary),classification_rows=summary.n.sum(),
                    segmentation=dense_files,segmentation_rows=dense_n)

    with ThreadPoolExecutor(9) as pool:
        return pd.DataFrame(pool.map(check, NEW + sorted(p.name for p in root.glob('*-best'))))


def audit_dev(root):
    expected = {'dev':(['KU','Ra'],['WB3','S1']), 'devred':(['EC'],['ES'])}
    zero = next(R.glob('E4/*dev0/scores.json')).parent
    rows = []
    for kind, (classes, masks) in expected.items():
        red = kind=='devred'
        d = 'EC' if red else 'KU'
        df = meta(d)
        ix,_ = subset('EC' if red else 'C2',d,df,'val')
        k = df.label.nunique() if red else 5
        seg = meta('ES' if red else 'WB')
        si = np.flatnonzero(seg.split=='val')
        assert len(ix)==(15172 if red else 2344) and len(si)==(2000 if red else 1026)
        if red:
            assert (split('C12','EC',df)[ix]=='test').sum()==5394
            assert (split('S4','ES',seg)[si]=='test').sum()==1000
        for m in ['DINOv2']+NEW:
            for i in ([0] if m=='DINOv2' else range(1,5)):
                p = zero if i==0 and not red else root/m/f'{kind}_{i}'
                scores = json.loads((p/'scores.json').read_text())
                for task in classes:
                    a = pd.read_csv(p/f'{task}.csv.gz')
                    assert np.array_equal(a.ix,ix)
                    f1 = cm_score(a.y.to_numpy(),a.pred.to_numpy(),k)[2].mean()
                    assert abs(scores[task]-f1)<1e-8
                for task in masks:
                    mode = 'zero_proto' if task=='S1' else 'full_proto'
                    base = p/'seg'/task
                    a = pd.read_csv(base/f'{mode}.csv.gz')
                    assert np.array_equal(a.ix,si)
                    with np.load(base/'counts.npz') as data:
                        cm = data[mode].sum(0).reshape((2,2) if red else (3,3))
                    assert abs(stats(cm)['miou']-scores[task])<1e-8
                assert abs(np.mean([scores[t] for t in classes+masks])-scores['score'])<1e-10
                rows.append(dict(model=m,step=i*1000,kind=kind,cls_n=len(ix),seg_n=len(si),**scores))
    a = pd.DataFrame(rows)
    dev = a[a.kind=='dev']
    for m in NEW:
        scores = dev[dev.model.isin(['DINOv2',m])].score.tolist()
        lock = json.loads((root/m/'selection.json').read_text())
        assert scores==lock['scores'] and lock['main']==4000 and lock['best']==np.argmax(scores)*1000
        assert (max(scores)-scores[-1]>.02)==lock['extra']==(root/(m+'-best')).exists()
    return a
