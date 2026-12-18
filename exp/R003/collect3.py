"""Merge facts by protocol key. No cross-class-count segmentation ranking."""
from pathlib import Path
import json,os,sys
import numpy as np
import pandas as pd
from models3 import EXTERNAL,NEW,R
from design import CROSS,INTRA
panel=next(R.glob('E1/*panel/color.txt')).parent
color=Path((panel/'color.txt').read_text())
fx=next(R.glob('E1/*freezecls/locked')).parent
def read(p,**extra):
    df=pd.read_csv(p)
    return df.assign(**extra)
def write(dest,name,items):
    if not items:return
    a=pd.concat(items,ignore_index=True)
    a.to_csv(dest/(name+'.csv'),index=False)
    return a
def main(dest,night=None):
    from collections import defaultdict
    dest.mkdir(parents=True,exist_ok=True)
    tables=defaultdict(list)
    ms=EXTERNAL+(NEW if night else [])
    if night:ms+=sorted(p.name for p in night.glob('*-best'))
    def add(name,p,**kw):
        if p.exists() and p.stat().st_size>2:tables[name].append(read(p,model=m,**kw))
    for m in ms:
        a=(panel if m in EXTERNAL else night)/m
        b=(color if m in EXTERNAL else night)/m
        for f in ['summary','classes']:add('classification_'+f,a/'classification'/f'{f}.csv')
        for segment in ['white','red','BBBC','BM49']:
            for p in (a/segment).glob('*/summary.csv'):add('segmentation',p)
        for d in ('WB','KRD'):
            p=a/'geometry'/d
            if (p/'stats.json').exists():
                stats=json.loads((p/'stats.json').read_text())
                data=np.load(p/'readout.npz')
                stats['spatial_entropy']=np.average(data['entropy'],weights=data['hist'].sum(1))
                if m!='ResNet50':stats['attention_entropy']=stats.pop('entropy')
                else:stats.pop('entropy',None)
                assert 0<=stats['spatial_entropy']<=1.000001
                tables['geometry'].append(pd.DataFrame([dict(model=m,dataset=d,**stats)]))
                add('deciles',p/'deciles.csv',dataset=d)
                if (p/'layers.npy').exists() and (panel/'DINOv2'/'geometry'/d/'layers.npy').exists():
                    import torch
                    from shift import cka
                    x,y=[torch.from_numpy(np.load(f)) for f in [panel/'DINOv2'/'geometry'/d/'layers.npy',p/'layers.npy']]
                    tables['cka'].append(pd.DataFrame([dict(model=m,dataset=d,layer=i+1,cka=cka(u,v)) for i,(u,v) in enumerate(zip(x,y))]))
        for t in ['attributes','source']:add(t,b/'attributes'/f'{t}.csv')
        for d in ['KU','Ace8','EC','WB','ES']:
            p=b/f'shift_{d}'
            for name in ('summary','layers','classes'):
                add('shift_'+name,p/(name+'.csv'),dataset=d,**({} if d in ('WB','ES') else {'task':d}))
    all_tables={name:write(dest,name,dfs) for name,dfs in tables.items()}
    if 'classification_summary' in all_tables:
        c=all_tables['classification_summary'].copy()
        c['task']=c.task.str.replace('IDB[0-4]','IDB',regex=True)
        c['mode']=c['mode'].str.replace('_(319|320|321)$','',regex=True)
        g=c.groupby(['model','task','mode','head'])
        avg=g[['macro','ba','Head','Medium','Tail']].mean().join(g.macro.std().rename('std')).reset_index()
        avg.to_csv(dest/'classification.csv',index=False)
        gap=avg.query("mode in ['zero','matched']").pivot(index=['model','task','head'],columns='mode',values='macro')
        if 'matched' in gap and 'zero' in gap:
            gap['drop']=gap['matched']-gap['zero']
            gap.to_csv(dest/'matched_drop.csv')
        h=avg.pivot(index=['model','task','mode'],columns='head',values='macro')
        if 'proto' in h:h.assign(linear_minus_proto=h.linear-h.proto).to_csv(dest/'linear_proto.csv')
    if 'segmentation' in all_tables:
        s=all_tables['segmentation'].copy()
        s['mode']=s['mode'].str.replace('_(319|320|321)_','_',regex=True)
        s=s.groupby(['model','task','mode','group','k']).mean(numeric_only=True).reset_index()
        s.to_csv(dest/'segmentation_means.csv',index=False)
        rows=[]
        for tag,base in [('S1','WB3'),('S2','WB3'),('S3','KRD')]:
            for h in ('linear','proto'):
                a=s[(s.task==tag)&(s['mode']=='zero_'+h)]
                b=s[(s.task==base)&(s['mode']=='full_'+h)]
                z=a.merge(b,on=['model','group','k'],suffixes=('_zero','_within'))
                rows.append(z.assign(head=h,drop=z.fg_within-z.fg_zero))
        write(dest,'seg_matched_drop',rows)
    if 'shift_summary' in all_tables:
        a=all_tables['shift_summary'].copy()
        a['metric']=a.macro.combine_first(a.fg) if 'fg' in a and 'macro' in a else a['fg' if 'fg' in a else 'macro']
        ids=['model','task','head']
        ref=a[a.view=='clean'][ids+['metric']].rename(columns={'metric':'clean'})
        shift=a.merge(ref,on=ids,validate='many_to_one')
        shift['drop']=shift.clean-shift.metric
        if 'aligned' in shift:shift['aligned']=shift.aligned.eq(True)
        else:shift['aligned']=False
        shift.to_csv(dest/'shift.csv',index=False)
    if night:
        scores=[]
        zero=next(R.glob('E4/*dev0/scores.json'))
        for m in NEW:
            for i in range(5):
                for kind in ['dev','devred']:
                    p=night/m/f'{kind}_{i}'/'scores.json' if i else zero if kind=='dev' else night/'DINOv2'/'devred_0'/'scores.json'
                    if p.exists():scores.append(dict(model=m,step=i*1000,kind=kind,**json.loads(p.read_text())))
        pd.DataFrame(scores).to_csv(dest/'development.csv',index=False)
    summary={k:len(v) for k,v in all_tables.items()}
    print('merged',summary)
    (dest/'counts.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':main(Path(os.environ['LAB_RUN_DIR']),Path(sys.argv[1]) if len(sys.argv)>1 else None)
