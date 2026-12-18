"""Verify run artifacts, integrate R001 references, export local diagnostics."""
from pathlib import Path
import os, json, gzip, sys
import numpy as np,pandas as pd
from concurrent.futures import ProcessPoolExecutor
from PIL import Image,ImageDraw
from functools import lru_cache
out=Path(os.environ['LAB_RUN_DIR']).relative_to(Path.cwd())
night=Path('runs/R002/E4/20261218-023200-night')
read=lambda p:json.loads(p.read_text())
cfg=read(night/'config.json')
trained={k:Path(v).relative_to(Path.cwd()) for k,v in read(night/'status.json')['trained'].items()}
old=['DINOv2','BloomS','RedDino','DINOv3']
new=['B0','M1','M2','M3','M4']
models=old+new
r1=Path('runs/R001')
def prev(e,name):return next((r1/e).glob('*-'+name))
ref=prev('E4','summary')
csv=pd.read_csv
def join(files):return pd.concat([csv(f) for f in files],ignore_index=True)
def save(x,file):x.to_csv(out/file,index=False)
six=['Ace','Ra','KU','HR','AML','MLL']
inside=['BMC','MLL','Ra','AML']
views=['clean','recon','D1_1.0','Raabin_1.0','AML_1.0','all_1.8','jitter_2.0','gray','solar']
def shift(m,d):
    return (night/m/('shift'+d) if m in new else prev('E2','paired'))/f'{m}_{d}'
def source(d):
    return next(p.parent for p in r1.glob('E*/*/'+d+'.ok') if p.parent.name.endswith(('-shared','-crop100','-crop40','-rgb','-parquet','-others','-fix')) and (d!='AML' or p.parent.name.endswith('shared')))
@lru_cache(16)
def images(d):return np.load(source(d)/(d+'.npy'),'r')
def getmetrics(m):
    base=night/m
    if m in new:
        c=join(sorted((base/'cpu').glob('*/results.csv')))
        s=csv(base/'dense/scores.csv')
        x=join(sorted((base/'cpu').glob('matrix_*/scores.csv')))
    else:
        z=csv(ref/'scores.csv')
        c=z[(z.model==m)&(z.task_type=='classification')].dropna(axis=1,how='all').copy()
        s=z[(z.model==m)&(z.task_type=='segmentation')].dropna(axis=1,how='all').copy()
        x=join(sorted(prev('E1','matrix').glob(m+'_*/scores.csv')))
        x=x[x.variant=='clean'].copy()
    assert len(c)==181 and len(s)==119 and len(x)==116,(m,len(c),len(s),len(x))
    x['kind']=np.select([x.source=='Ra2',x.source==x.target,x.source.isin(six),x.target.str.contains('40X')],['micro','own','cross','zoom'],default='device')
    a=csv(base/'extra/attributes.csv').assign(model=m)
    z=csv(base/'extra/geometry.csv')
    geo=np.load(base/'extra/geometry.npz')
    g=[]
    for k,n in [('six',1890),('WB',512)]:
        u=z[z.pool==k]
        assert len(u)==n and not u.duplicated(['dataset','index']).any()
        g.append(dict(model=m,pool=k,rank=float(geo[k+'_rank']),**u[['cos','max_median','max_min','nuc','cyto','bg']].mean().to_dict()))
    q=join([shift(m,d)/'scores.csv' for d in ['Ace','KU','WB']])
    q=q[q.view.isin(views)].copy()
    assert len(q)==36 and len(a)==15
    q['metric']=q.macro_f1.fillna(q.miou)
    h=base/'hue' if m in new else prev('E3','probes')
    hh=csv(h/'six.csv')
    hue={'model':m}
    for v in ['clean','uniform']:
        hue[v]=hh[(hh.task=='six_'+m+'_dataset')&(hh.view==v)].macro_f1.item()
    for d in ['Ace','KU']:
        for v in ['clean','90']:
            f=h/(d+'_'+v+'.json') if m in new else h/'raw'/f'{d}_{m}__{v}.json'
            row=read(f)
            j=[i for i,t in enumerate(row['labels']) if t.lower()=='eosinophil'][0]
            hue[d+v]=row['recall'][j]
            hue[d+v+'_n']=sum(row['confusion'][j])
    return c,s,x,a,pd.DataFrame(g),q,pd.DataFrame([hue])
def verify(p,expected,stat,kind):
    t=csv(p)
    assert len(t)==expected and not t['index'].duplicated().any(),p
    assert np.isfinite(t[['confidence','loss']]).all().all(),p
    if kind=='cls':
        y=t.label.to_numpy(int);pred=t.pred.to_numpy(int)
        cm=np.asarray(read(p.parent/(p.name[:-7]+'.json'))['confusion'])
        n=len(cm)
        assert np.array_equal(cm,np.bincount(y*n+pred,minlength=n*n).reshape(n,n)),p
        den=cm.sum(1)+cm.sum(0)
        valid=den>0
        assert abs(np.mean(2*cm.diagonal()[valid]/den[valid])-stat)<2e-6,p
    else:
        assert t.foreground.between(0,1).all() and t.dice_fg.dropna().between(0,1).all(),p
    return t
def audit(m):
    b=night/m
    c,s,x,a,g,q,h=getmetrics(m)
    log=[];byarea=[];byclass=[];worst=[];errors=[]
    for row in c.itertuples():
        path=b/'cpu'/f'{m}_{row.dataset}'/f'{row.mode}_{row.head}_{row.seed}.csv.gz'
        df=verify(path,row.n,row.macro_f1,'cls')
        log.append([path,row.n])
        if row.mode=='full' and row.head=='linear':
            labels=read(path.parent/'full_linear_0.json')['labels']
            for k,sub in df.groupby('label'):
                byclass.append([m,row.dataset,labels[k],len(sub),(sub.label==sub.pred).mean(),sub.confidence.mean()])
            errors.append(df[df.label!=df.pred].nlargest(16,'loss').assign(dataset=row.dataset))
    for row in x.itertuples():
        path=b/'cpu'/('matrix_'+('Ra' if row.source=='Ra2' else row.source))/(row.target+'__clean__'+row.probe+'.csv.gz')
        verify(path,row.n,row.macro_f1,'cls')
        log.append([path,row.n])
    for row in s.itertuples():
        path=b/'dense'/(row.file+'.csv.gz')
        df=verify(path,row.n,row.miou,'seg')
        log.append([path,row.n])
        assert abs(np.nanmean([getattr(row,'iou'+str(j)) for j in range(6)])-row.miou)<2e-6
        for rng,t in df.groupby(pd.cut(df.foreground,[-.001,.05,.15,.30,.50,1]),observed=True):
            byarea.append([m,row.file,str(rng),len(t),t.dice_fg.count(),t.dice_fg.mean()])
        if row.mode=='zero':
            # Use exactly the same tie order as dense.assess when >16 rows have Dice zero.
            order=df.dice_fg.fillna(-1).to_numpy(dtype='float32').argsort()[:16]
            worst.append(df.iloc[order].assign(file=row.file,rank=range(16)))
    for row in a.itertuples():
        if row.task.endswith('_global'):continue
        path=b/'extra/attr'/(row.task+'_'+row.group+'.csv.gz')
        verify(path,row.n,row.macro_f1,'cls')
        log.append([path,row.n])
    for d in ['Ace','KU','WB']:
        path=shift(m,d)/'per_sample.csv.gz'
        df=csv(path)
        assert not df.duplicated(['id','task','view']).any()
        for row in q[q.dataset==d].itertuples():
            sub=df[(df.task==row.task)&(df.view==row.view)]
            assert len(sub)==row.n and abs(sub.cosine_drift.mean()-row.cosine_drift)<1e-5
        assert len(df)==q[q.dataset==d].n.sum()
        log.append([path,len(df)])
    for path in (b/'hue').rglob('*.csv.gz'):
        n=len(csv(path))
        assert n in (22220,3099,5765)
        log.append([path,n])
    save(pd.DataFrame(log,columns=['path','n']),m+'_verified.csv')
    save(pd.DataFrame(byarea,columns=['model','task','area','n','valid','dice_fg']),m+'_area.csv')
    save(pd.DataFrame(byclass,columns=['model','dataset','label','n','recall','confidence']),m+'_classes.csv')
    e=pd.concat(errors).nlargest(16,'loss')
    w=pd.concat(worst).nsmallest(16,'dice_fg')
    assert len(e)==len(w)==16 and w.dice_fg.notna().all()
    save(e,m+'_errors.csv');save(w,m+'_lowdice.csv')
    canvas=Image.new('RGB',(4*202,4*232),'white');draw=ImageDraw.Draw(canvas)
    seg=Image.new('RGB',(2*322,8*140),'white');ds=ImageDraw.Draw(seg)
    for j,r in enumerate(e.itertuples()):
        xx,yy=(j%4)*202,(j//4)*232
        im=Image.fromarray(images(r.dataset)[r.index])
        labels=read(b/'cpu'/f'{m}_{r.dataset}'/'full_linear_0.json')['labels']
        canvas.paste(im.resize((196,196)),(xx,yy+31))
        draw.text((xx,yy),f'{r.dataset} #{r.index}  loss {r.loss:.2f}\n{labels[r.label]} > {labels[r.pred]}',fill='black')
    for j,r in enumerate(w.itertuples()):
        xx,yy=(j%2)*322,(j//2)*140
        im=Image.open(b/'dense'/(r.file+'_worst.png'))
        # R001 montage sorts missing Dice first. Locate the row in that exact order.
        vals=csv(b/'dense'/(r.file+'.csv.gz'))
        i=np.flatnonzero(vals.dice_fg.fillna(-1).to_numpy(dtype='float32').argsort()[:16]==vals.index[vals['index']==r.index][0])
        assert len(i)==1 and i[0]==r.rank
        y=int(i[0])*118
        seg.paste(im.crop((0,y,300,y+118)),(xx,yy+17))
        ds.text((xx,yy),f'{r.file}  #{r.index}',fill='black')
    canvas.save(out/(m+'_errors.png'));seg.save(out/(m+'_lowdice.png'))
    print(m,'verified',len(log),sum(n for _,n in log),flush=True)
def run():
    assert not read(night/'status.json')['issues']
    for m in new:
        train=trained[m]
        z=pd.read_json(train/'steps.jsonl',lines=True)
        assert z.step.tolist()==list(range(1,4001)) and np.isfinite(z[['loss','grad','cls','patch']]).all().all()
        assert z.reserved.max()<14 and (train/'done').exists()
        for k in range(1000,4001,1000):assert (train/f'ema{k}.pt').stat().st_size>80*1024**2
        assert len(list((night/m).glob('*/complete')))==12
    for name,parts in zip(['classification','dense','transfer','attr','geometry','shifts','hue'],zip(*(getmetrics(m) for m in models))):
        df=pd.concat(parts,ignore_index=True)
        save(df,name+'.csv')
        print(name,len(df))
    with ProcessPoolExecutor(5) as pp:list(pp.map(audit,new))
if __name__=='__main__':run()
