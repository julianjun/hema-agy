"""Reconcile actual sample-level artifacts with their own denominators."""
from collect3 import *
import ast
from class3 import cm_score
from dense3 import stats,meta
def verify(dest,night=None):
    ms=NEW if night else EXTERNAL
    counts=[];pairs=[];groups=[];cases=[];calibration=[]
    for m in ms:
        a=(night or panel)/m
        b=(night or color)/m
        c=a/'classification'
        summary=pd.read_csv(c/'summary.csv')
        assert len(summary)==438 and not summary.duplicated(['task','mode','head']).any()
        for r in summary[summary['mode'].isin(['full','zero'])].itertuples():
            p=c/r.task/f'{r.mode}_{r.head}.csv.gz'
            f=pd.read_csv(p)
            assert len(f)==r.n==f.ix.nunique()
            cm,rec,f1=cm_score(f.y.to_numpy(),f.pred.to_numpy(),r.k)
            assert abs(f1.mean()-r.macro)<1e-8 and abs(rec.mean()-r.ba)<1e-8
            counts.append([m,r.task,r.mode,r.head,len(f),len(cm)])
            good=f.pred==f.y
            for bucket,g in f.groupby(np.minimum(9,(10*f.confidence).astype(int))):
                calibration.append([m,r.task,r.head,bucket,len(g),g.confidence.mean(),(g.y==g.pred).mean()])
            if r.head=='linear':
                f=f.assign(model=m,task=r.task,correct=good)
                for name in ['patient','edge','label']:
                    if name in f:
                        x=f.groupby(name,dropna=False).correct.agg(['size','mean']).reset_index()
                        x.columns=['level','n','accuracy']
                        groups.append(x.assign(model=m,task=r.task,factor=name))
                cases.append(f)
        for d in ['Ace8','EC','KU']:
            sub=b/f'shift_{d}'
            for h in ['linear','proto']:
                clean=pd.read_csv(sub/f'clean_{h}_0.csv.gz')
                ref=pd.read_csv(c/d/f'full_{h}.csv.gz').set_index('ix').loc[clean.ix].reset_index()
                self_=pd.read_csv(sub/f'self_{h}_0.csv.gz')
                assert np.array_equal(clean.ix,self_.ix) and np.array_equal(clean.y,ref.y)
                assert np.array_equal(clean.y,self_.y)
                pairs.append([m,d,h,len(clean),(clean.pred!=ref.pred).sum(),(clean.pred!=self_.pred).sum()])
        for name in ['red','white','BM49','BBBC']:
            for path in (a/name).glob('*/summary.csv'):
                tab=pd.read_csv(path)
                cells=np.load(path.parent/'counts.npz')
                for r in tab[tab.group=='all'].itertuples():
                    cm=cells[r.mode].sum(0).reshape(r.k,r.k)
                    assert len(cells[r.mode])==r.n
                    assert abs(stats(cm)['fg']-r.fg)<1e-8
                    assert np.array_equal(cm,np.array(ast.literal_eval(r.cm)))
                    counts.append([m,r.task,r.mode,'dense',r.n,r.k])
                    if r.mode not in ['full_linear','zero_linear']:continue
                    f=pd.read_csv(path.parent/f'{r.mode}.csv.gz')
                    assert len(f)==r.n==f.ix.nunique()
                    masks={'small':f.area<.1,'offcenter':f.offset>.2,'edge':f.edge==1,'multi':f.objects>1}
                    for name_,test in masks.items():
                        if name_!='small' and f.edge.isna().all():continue
                        for j in [False,True]:
                            sub=(test==j).to_numpy()
                            if sub.any():
                                v=stats(cells[r.mode][sub].sum(0).reshape(r.k,r.k))
                                groups.append(pd.DataFrame([dict(level=str(j),n=sub.sum(),model=m,task=r.task,factor=name_,**v)]))
        print('verified',m)
    pd.DataFrame(pairs,columns=['model','dataset','head','n','repeat_flips','self_flips']).to_csv(dest/'paired_checks.csv',index=False)
    pd.DataFrame(counts,columns=['model','task','mode','head','n','k']).to_csv(dest/'denominators.csv',index=False)
    pd.DataFrame(calibration,columns=['model','task','head','bin','n','confidence','accuracy']).to_csv(dest/'calibration.csv',index=False)
    write(dest,'groups',groups)
    pd.concat(cases,ignore_index=True).to_csv(dest/'classification_predictions.csv.gz',index=False,compression={'method':'gzip','compresslevel':1})
    (dest/'verified').touch()
def diagnostics(dest,night=None):
    from charts3 import axes,save,plt,PdfPages
    from sklearn.decomposition import PCA
    ms=NEW if night else EXTERNAL
    cal=pd.read_csv(dest/'calibration.csv')
    with PdfPages(dest/'diagnostics.pdf') as pdf:
        for m in ms:
            a=(night or panel)/m
            base=night/m/'extract'/m if night else fx/m
            frames=[];ys=[];ds=[]
            from design import FIVE,mature
            for d in ['Ace8','KU','HR','Cyto']:
                df=meta(d)
                y=df.label.map(mature)
                blocks=[np.load(f,mmap_mode='r') for f in sorted(base.glob(f'{d}.*.npy'))]
                x=np.concatenate(blocks)
                for k in FIVE:
                    ix=np.flatnonzero((df.split=='train')&(y==k))[:128]
                    frames.append(x[ix]);ys.extend([k]*len(ix));ds.extend([d]*len(ix))
            x=np.concatenate(frames)
            emb=PCA(2,random_state=319).fit_transform(x/np.maximum(1.e-8,np.linalg.norm(x,axis=1,keepdims=True)))
            fig,ax=axes(1,2,m+'   /   paired PCA projections • training only',12,5)
            for axis,v in zip(ax,[ys,ds]):
                for k in sorted(set(v)):
                    z=emb[np.array(v)==k]
                    axis.scatter(*z.T,s=5,alpha=.6,label=k)
                axis.legend();axis.set(xlabel='PC1',ylabel='PC2')
            pdf.savefig(fig);plt.close(fig)
            cc=pd.read_csv(a/'classification'/'classes.csv')
            for t,g in cc[(cc['mode'].isin(['zero','full']))&(cc['head']=='linear')].groupby('task'):
                fig,ax=axes(1,2,f'{m}  /  {t}   •   linear',13,6)
                mat=np.array([ast.literal_eval(s) for s in g.cm])
                ax[0].imshow(mat/mat.sum(1,keepdims=True).clip(1),vmin=0,vmax=1,cmap='GnBu')
                ax[0].set(xticks=np.arange(len(g)),yticks=np.arange(len(g)),xlabel='Prediction (index)',ylabel='True label',title='Within-class proportion')
                ax[0].set_yticklabels(g.label,fontsize=7)
                ax[0].tick_params(axis='x',labelsize=6)
                sub=cal[(cal.model==m)&(cal.task==t)]
                for h,v in sub.groupby('head'):ax[1].plot(v.confidence,v.accuracy,'o-',label=h)
                ax[1].plot([0,1],[0,1],'--',color='gray')
                ax[1].set(xlim=(0,1),ylim=(0,1),xlabel='Confidence',ylabel='Accuracy',title='Reliability • ten bins')
                ax[1].legend()
                pdf.savefig(fig);plt.close(fig)
if __name__=='__main__':verify(Path(os.environ['LAB_RUN_DIR']))
