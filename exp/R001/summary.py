"""Aggregate only from completed output directories; no fitted scores are changed."""
from domain import *
from report import plt,PdfPages,read,write,names,palette
from scipy.stats import spearmanr
from dense import allseg,segB
from classify import inside,datasets
chart=out/'charts';chart.mkdir(exist_ok=True)
names.update({'ResNet50':'ResNet-50','Red224':'RedDino-S 224'})
def find(e,name):
    z=list(R.glob(f'{e}/*-{name}'))
    assert len(z)==1,z
    return z[0]
def curves():
    for dset in [six,segA,devices]:
        with PdfPages(chart/f'E1_colors_{dset[0]}.pdf') as pdf:
            fig,axs=plt.subplots(2,3,figsize=(12,7))
            for ax,d in zip(axs.flat,dset):
                a=basis(d)['full']
                ax.scatter(a[:,1],a[:,2],s=4,c=a[:,0],vmin=0,vmax=100,cmap='viridis')
                ax.set_title(d);ax.set_xlim(-55,65);ax.set_ylim(-65,65)
                ax.set_xlabel('a*');ax.set_ylabel('b*')
            for ax in axs.flat[len(dset):]:ax.axis('off')
            fig.tight_layout();pdf.savefig(fig);plt.close(fig)
def e1():
    cls=find('E1','matrix');seg=find('E1','dense')
    dist={(r['source'],r['target']):r for r in read(basispath()/'distance.csv')}
    results=[];corr=[];recalls=[]
    for typ,src,metric in [('classification',cls,'macro_f1'),('segmentation',seg,'miou')]:
        data={}
        for p in src.glob('*/scores.csv'):
            for r in read(p):
                m,s,t,method,v=[r[k] for k in ['model','source','target','probe','variant']]
                data[m,s,t,method,v]=r
                if typ=='classification':
                    stat=json.loads((p.parent/f'{t}__{v}__{method}.json').read_text())
                    for i,l in enumerate(stat['labels']):
                        recalls.append(dict(model=m,source=s,target=t,method=method,view=v,label=l,n=sum(stat['confusion'][i]),recall=stat['recall'][i]))
                results.append(dict(task=typ,**r))
        print(typ,len(data))
        assert len(data)==(320 if typ=='segmentation' else 2420),len(data)
        joined=[]
        for (m,s,t,method,v),r in data.items():
            if s=='Ra2':continue
            own=float(data[m,s,s,method,'clean'][metric]);plain=float(data[m,s,t,method,'clean'][metric])
            score=float(r[metric]);drop=own-plain
            f=dist.get((s,t),{})
            joined.append(dict(**r,own=own,plain=plain,drop=drop,recovery=score-plain,proportion=(score-plain)/drop if drop>0 else '',
                               **{k:f.get(k,0) for k in ['full','nonwhite','angle','p99']}))
        write(typ+'.csv',joined)
        with PdfPages(chart/f'E1_{typ}.pdf') as pdf:
            for m in models[:5]:
                for probe in (['dense'] if typ=='segmentation' else ['linear','1nn']):
                    ds=segA if typ=='segmentation' else six
                    subset=[r for r in joined if r['model']==m and r['probe']==probe and r['variant']=='clean' and r['source']!=r['target'] and r['source'] in ds]
                    fig,axes=plt.subplots(2,2,figsize=(13,9))
                    for ax,key in zip(axes.flat,['full','nonwhite','angle','p99']):
                        pairs=defaultdict(list)
                        for r in subset:
                            x=float(r[key]);y=r['drop']*100
                            ax.scatter(x,y,s=16,color=palette[0])
                            ax.annotate(r['source']+'>'+r['target'],(x,y),xytext=(1,2),textcoords='offset points',fontsize=6)
                            pairs[tuple(sorted((r['source'],r['target'])))].append((x,y))
                        assert all(len(p)==2 for p in pairs.values())
                        means=np.array([np.mean(p,axis=0) for p in pairs.values()])
                        rho=spearmanr(*means.T).statistic
                        corr.append(dict(model=m,probe=probe,distance=key,n_pairs=len(means),rho=rho))
                        ax.set_title(f'{key}   |   pair-mean Spearman {rho:.3f}',loc='left')
                        ax.set_ylabel('Source to target drop (pp)')
                    fig.suptitle(names[m]+'    /    '+probe+'    /    arrows shown separately; correlations use undirected pairs')
                    fig.tight_layout();pdf.savefig(fig);plt.close(fig)
    write('correlations.csv',corr);write('recall.csv',recalls);write('all.csv',results)
    curves()
def e4():
    cls=find('E4','classification');seg=find('E4','dense')
    rows=[];f1=[];sets=defaultdict(list)
    for typ,src in [('classification',cls),('segmentation',seg)]:
        for p in src.glob('*/'+('results.csv' if typ=='classification' else 'scores.csv')):
            data=read(p)
            for r in data:
                m,d,mode,method,task,s=[r[k] for k in ['model','dataset' if typ=='classification' else 'target','mode','head','task','source']]
                if typ=='classification':
                    stem=f"{mode}_{method}_{r['seed']}"
                    meta1=json.loads((p.parent/(stem+'.json')).read_text())
                    for k,label in enumerate(meta1['labels']):
                        f1.append(dict(**r,label=label,f1=meta1['f1'][k],count=sum(meta1['confusion'][k])))
                score=float(r['macro_f1' if typ=='classification' else 'miou'])
                sets[typ,m,d,s,task,mode,method].append(score)
                domain='internal' if d in (inside+['D1','RG','Nu','KRD']) else 'external'
                seen=('reported' if (m.startswith('Bloom') and d in inside+['D1','D2','RG','Nu']) or (m.startswith('Red') and d in ['Ra','RG']) else 'unknown')
                rows.append(dict(dict(task_type=typ,domain=domain,exposure=seen),**r))
    assert len(list(cls.glob('*/results.csv')))==72
    assert len(list(seg.glob('*/scores.csv')))==7
    write('scores.csv',rows);write('f1.csv',f1)
    means=[];radar=defaultdict(dict)
    for (typ,m,d,s,task,mode,method),scores1 in sets.items():
        assert len(scores1)==(3 if mode in ['paired5','full5','support5'] else 1)
        avg=float(np.mean(scores1));std=np.std(scores1,ddof=1) if len(scores1)>1 else ''
        means.append(dict(task_type=typ,model=m,dataset=d,source=s,task=task,mode=mode,head=method,mean=avg,std=std))
        if method!='linear' and typ=='classification' or method=='proto':continue
        if mode not in ('full','zero','paired5','support5'):continue
        group={'paired5':'five','support5':'five'}.get(mode,mode)
        radar[m][typ,group,d,s,task]=avg
    for m in models+['Red224']:
        for d in ['BM49','BBBC']:
            means.append(dict(task_type='segmentation',model=m,dataset=d,source='N/A',task='bin',mode='zero',head='N/A',mean='N/A',std=''))
    for m in models:
        means.append(dict(task_type='classification',model=m,dataset='TestB',source='N/A',task='two',mode='paired5',head='N/A',mean='N/A',std=''))
    write('summary.csv',means)
    pairs=[]
    for (typ,m,d,s,task,mode,method),vs in sets.items():
        if mode!='zero':continue
        for head in ['linear','proto']:
            target='paired5' if typ=='classification' else 'support5'
            a=sets[typ,m,d,d,task,target,head]
            assert len(a)==3
            pairs.append(dict(task_type=typ,model=m,dataset=d,source=s,task=task,head=head,zero=vs[0],mean5=np.mean(a),sd5=np.std(a,ddof=1),gain_pp=100*(np.mean(a)-vs[0])))
    write('paired.csv',pairs)
    for typ in ['classification','segmentation']:
        gain=[r['gain_pp'] for r in pairs if r['task_type']==typ and r['head']=='linear' and r['model']!='Red224']
        print('paired gain pp',typ,len(gain),np.percentile(gain,[0,50,100]))
    keys=set.intersection(*(set(radar[m]) for m in models))
    axes=[(t,g) for t in ['classification','segmentation'] for g in ['full','zero','five']]
    theta=np.linspace(0,2*np.pi,6,endpoint=False)
    fig,ax=plt.subplots(figsize=(9,7),subplot_kw={'projection':'polar'})
    lines=[]
    for m,c in zip(models,palette+['#6e7483']):
        values=[]
        for typ,g in axes:
            a=[radar[m][k] for k in keys if k[:2]==(typ,g)]
            assert a
            values.append(np.mean(a));lines.append(dict(model=m,task=typ,group=g,n=len(a),mean=values[-1]))
        ax.plot(np.r_[theta,0],values+values[:1],'.-',color=c,label=names[m])
    ax.set_xticks(theta,[t[:3].upper()+' '+g for t,g in axes]);ax.set_ylim(0,1)
    ax.legend(bbox_to_anchor=(1.04,1),frameon=False)
    ax.set_title('Common tasks only   /   classification macro-F1 and segmentation mIoU',pad=24)
    fig.tight_layout();fig.savefig(chart/'E4_radar.pdf',bbox_inches='tight');plt.close(fig)
    write('radar.csv',lines)
    with PdfPages(chart/'E4_area.pdf') as pdf:
        for m in models+['Red224']:
            fig,axs=plt.subplots(2,4,figsize=(14,7))
            for d,ax in zip(allseg,axs.flat):
                task='tri' if d in segA else 'bin'
                p=seg/m/f'{d}_{d}_{task}_full_0.csv.gz'
                with gzip.open(p,'rt') as f:a=list(csv.DictReader(f))
                ax.scatter([float(r['foreground']) for r in a],[float(r['dice_fg']) for r in a],s=5,alpha=.5)
                ax.set_title(d+'    n='+str(len(a)));ax.set_ylim(0,1.01)
            fig.suptitle(names[m]+'   /   within-domain full labels')
            fig.supxlabel('Foreground fraction');fig.supylabel('Foreground Dice')
            fig.tight_layout();pdf.savefig(fig);plt.close(fig)
if __name__=='__main__':
    (e1 if os.environ['LAB_EXP']=='E1' else e4)()

def verify_dense():
    exp=os.environ['LAB_EXP']
    root=find(exp,'dense')
    coverage={};supports={};checks=[]
    for path in sorted(root.glob('*/scores.csv')):
        m=path.parent.name
        assert (path.parent/'done').is_file()
        rows=read(path)
        if exp=='E4':
            manifest=json.loads((path.parent/'support.json').read_text())
            for key,s in manifest.items():
                d=key.split('_')[0]
                assert len(set(s))==5
                assert supports.setdefault(key,s)==s,(key,m)
                assert all(meta(d)[i]['split']=='train' for i in s)
        for r in rows:
            d=r['target']
            assert np.isfinite(float(r['miou']))
            k=sum(bool(r['iou'+str(j)]) for j in range(6))
            for metric in ['iou','dice']:
                value=np.nanmean([float(r[metric+str(j)]) for j in range(k)])
                assert abs(value-float(r['miou' if metric=='iou' else 'dice']))<1e-5
            path1=path.parent/(r['file']+'.csv.gz')
            with gzip.open(path1,'rt') as f:
                a=np.loadtxt(f,skiprows=1,delimiter=',')
            query=ids(d,'test')
            assert len(a)==len(query)==int(r['n']) and np.array_equal(a[:,0],query)
            assert np.isfinite(a[:,[1,3,4]]).all()
            assert np.all((a[:,1]>=0)&(a[:,1]<=1))
            checks.append(dict(model=m,code=r['file'],n=len(a)))
        coverage[m]=len(rows)
    assert set(coverage.values())==({64} if exp=='E1' else {119})
    print('seg verified',coverage,'sample rows',sum(a['n'] for a in checks))
    write('verified_dense.csv',checks)
if __name__=='__main__':verify_dense()
