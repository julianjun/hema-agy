from collect import *
verified=Path('runs/R002/E4/20261218-110308-verified')
c,s,x,a,g,q,h=[csv(verified/(k+'.csv')) for k in ['classification','dense','transfer','attr','geometry','shifts','hue']]
h=h.set_index('model').loc[models]
def pivot(d,idx,v):
    return d.pivot_table(index=idx,columns='model',values=v,aggfunc='mean')[models]
def mc(d,k,n):
    assert (d.groupby('model').size().reindex(models)==n).all(),(n,d.groupby('model').size())
    return d.groupby('model')[k].mean().loc[models]
def cm(mode,head='linear',n=12):
    return mc(c[(c['mode']==mode)&(c['head']==head)],'macro_f1',n)
def sm(mode,head='full',n=13):
    return mc(s[(s['mode']==mode)&(s['head']==head)],'miou',n)
main=pd.DataFrame(dict(C=cm('full'),C0=cm('zero'),C5=cm('paired5',n=36),S=sm('full'),S0=sm('zero',n=28),S5=sm('support5','linear',39)))
for r in csv(ref/'radar.csv').itertuples():
    if r.model in old:
        k=r.task[0].upper()+dict(full='',zero='0',five='5')[r.group]
        assert abs(main.loc[r.model,k]-r.mean)<1e-6
main['in4']=mc(c[(c['mode']=='full')&(c['head']=='linear')&c.dataset.isin(inside)],'macro_f1',4)
main['tri']=mc(s[(s['mode']=='zero')&(s.task=='tri')],'miou',12)
main['Cproto']=cm('paired5','proto',36)
main['Sproto']=sm('support5','proto',39)
for kind,n in [('cross',30),('device',12),('zoom',4),('own',10),('micro',2)]:
    for probe in ['linear','1nn']:
        main[kind+'_'+probe]=mc(x[(x.kind==kind)&(x.probe==probe)],'macro_f1',n)
main['gap']=main.cross_1nn-main.cross_linear
def attr(task,group='all'):
    return mc(a[(a.task==task)&(a.group==group)],'macro_f1',9//9)
cond=pivot(a[(a.task=='cytoplasm_colour')&(a.group!='all')],'group','macro_f1').T
attrtab=pivot(a[a.group=='all'],'task','macro_f1').T
attrtab['cond']=cond.mean(axis=1)
def shift_table(d,k='metric'):
    z=q[(q.dataset==d)&(q.task==dict(KU='label',WB='seg',Ace='five')[d])]
    assert (z.groupby('model').size()==9).all()
    return pivot(z,'view',k).T[views]
wb=shift_table('WB')
perturb=pd.DataFrame(dict(clean=wb.clean,jitter=wb['jitter_2.0']-wb.clean,od=wb['AML_1.0']-wb.clean,
    drift=shift_table('WB','cosine_drift')['jitter_2.0'],gray=wb.clean-wb.gray,cond=cond.mean(axis=1),source=h.clean,
    ace=h.Ace90-h.Aceclean,ku=h.KU90-h.KUclean))
logs={m:pd.read_json(trained[m]/'steps.jsonl',lines=True) for m in new}
gates={m:read(Path(cfg['gates'][m])) for m in new}
dev=[]
for m in new:
    for i in range(0,4001,1000):
        row=read(night/(m if i else 'DINOv2')/('dev_'+str(i))/'val.json')
        row.update(model=m,step=i)
        for k in ['linear','1nn']:row[k]=np.mean([row[d+'_'+k] for d in ['BMC','Ace','KU']])
        row['seg']=(row['D2']+row['WB'])/2
        assert abs(row['score']-(row['linear']+row['seg'])/2)<1e-6
        dev.append(row)
dev=pd.DataFrame(dev)
for m in new:
    v=dev[dev.model==m]
    assert v.score.max()-v.score.iloc[-1]<=.02
    assert np.allclose(v.score,read(night/m/'selection.json')['scores'])
for t,cols in [(c,['dataset','source','task','mode','head','seed']),(s,['target','source','task','mode','head','seed']),(x,['source','target','probe']),(q,['dataset','task','view'])]:
    assert (t.groupby(cols).n.nunique()==1).all()
    assert (t.groupby(cols).model.nunique()==9).all()
if __name__=='__main__':
    for name,t in [('main',main),('attributes',attrtab),('conditional',cond),('stain',perturb)]:
        print(name,(t*100).round(3).to_string())
        t.to_csv(out/(name+'.csv'))
    save(dev,'dev.csv')
    print(dev.round(4).to_string(index=False))
