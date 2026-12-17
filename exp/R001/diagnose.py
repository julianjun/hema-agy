"""Diagnostic plots. Only aggregate/feature plots under charts/ may be exported."""
from common import *
from aug import draw_aug
from report import read,write,plt,PdfPages,names,palette
from sklearn.neighbors import NearestNeighbors
from sklearn.decomposition import PCA
os.environ['NUMBA_NUM_THREADS']='1'
os.environ['NUMBA_CACHE_DIR']=str(out/'numba')
chart=out/'charts'
chart.mkdir(exist_ok=True)
env=next(R.glob('E3/*-envelope'))
src=next(R.glob('E3/*-probes'))
def colorfig():
    a=read(env/'color_samples.csv')
    views=['clean','jitter','hema','solar','gray','mix']
    fig,axes=plt.subplots(2,3,figsize=(12,7),sharex=True,sharey=True)
    base=np.load(env/'boundary.npz')
    for ax,v in zip(axes.flat,views):
        ps=np.array([[float(r['pc1']),float(r['pc2']),float(r['outside_lab'])] for r in a if r['view']==v])
        for k,c,label in [(0,'#08667c','Inside'),(1,'#d44626','Outside')]:
            s=ps[ps[:,2]==k]
            ax.scatter(s[:,0],s[:,1],s=2,alpha=.36,color=c,label=label)
        ax.set_title(f'{v}    {ps[:,2].mean():.1%} outside',loc='left')
    axes[0,0].legend(frameon=False,markerscale=4)
    fig.suptitle('Color statistics on validation cells   |   99th percentile in six dimensions')
    fig.supxlabel('Training PC 1');fig.supylabel('Training PC 2')
    fig.tight_layout();fig.savefig(chart/'E3_color.pdf');plt.close(fig)
    torch.cuda.set_device(1)
    for cell in ['eosinophil','basophil','lymphocyte']:
        fig,axes=plt.subplots(6,5,figsize=(13,12),height_ratios=[3,1]*3)
        ix=ids('WB','val',lambda r:r['five']==cell)[:3]
        mask=np.load(rgb/'WB_mask.npy',mmap_mode='r')[ix]
        x=get('WB',ix)
        for j,v in enumerate(['clean','jitter','solar','gray','mix']):
            y=draw_aug(x,ix,v,base['W']).cpu().numpy()
            for k,img in enumerate(y):
                ax=axes[k*2,j];ax.imshow(img);ax.axis('off')
                ax.set_title(v+'   #'+meta('WB')[ix[k]]['id'])
                h=axes[k*2+1,j]
                for reg,style in [(mask[k]==2,'-'),((mask[k]==1)|(mask[k]==5),'--')]:
                    for ch,c in enumerate(['#d04747','#308542','#305abe']):
                        hist,bins=np.histogram(img[reg,ch],bins=32,range=(0,256))
                        h.plot(bins[:-1],hist/max(hist.sum(),1),style,color=c,lw=1)
                h.set_yticks([])
        fig.suptitle(cell+'    |    RGB distribution: nucleus (solid), cytoplasm (dashed)')
        fig.tight_layout();fig.savefig(out/f'{cell}.png',dpi=115);plt.close(fig)

def projection(task):
    import umap
    man=read(src/f'{task}_manifest.csv')
    counts=Counter((r['split'],r['dataset'],r['label']) for r in man)
    table(out/(task+'_counts.csv'),[dict(split=a,dataset=b,label=c,n=n) for (a,b,c),n in counts.items()])
    # All balanced training cells for six; fixed shared drawing subset for devices.
    train=np.array([i for i,r in enumerate(man) if r['split']=='train'])
    idx=np.sort(np.random.default_rng(62).choice(train,min(5000,len(train)),replace=False))
    labels=np.array([man[i]['label'] for i in idx]);domain=np.array([man[i]['dataset'] for i in idx])
    stats=[]
    with PdfPages(chart/f'E3_{task}.pdf') as pdf:
        for m in names:
            zs=[np.load(src/f'{task}_{m}_{v}.npy',mmap_mode='r')[idx] for v in ['clean','uniform']]
            x=norm(np.concatenate(zs))
            pcs=PCA(50,random_state=23).fit_transform(x)
            pts=umap.UMAP(n_components=2,random_state=23,n_jobs=1).fit_transform(pcs)
            np.savez(out/f'{task}_{m}.npz',manifest_rows=idx,xy=pts)
            fig,axes=plt.subplots(2,2,figsize=(12,8))
            for k,z in enumerate(np.split(pts,2)):
                neigh=NearestNeighbors(n_neighbors=15).fit(z).kneighbors(return_distance=False)
                for j,(tag,lab) in enumerate([('cell',labels),('source',domain)]):
                    ax=axes[k,j]
                    purity=(lab[neigh]==lab[:,None]).mean()
                    desc=['Original','Recolored'][k]
                    stats.append(dict(model=m,view=desc,task=tag,n=len(z),agreement=purity))
                    for q,label in enumerate(sorted(set(lab))):
                        xy=z[lab==label];ax.scatter(*xy.T,s=3,label=label,color=plt.cm.tab20(q))
                    ax.set_title(f'{desc}   |   {tag}   |   15-neighbor agreement {purity:.1%}',loc='left')
                    ax.set_xticks([]);ax.set_yticks([])
                    ax.set_xlim(pts[:,0].min()-1,pts[:,0].max()+1);ax.set_ylim(pts[:,1].min()-1,pts[:,1].max()+1)
                    if not k:ax.legend(loc='center left',bbox_to_anchor=(1,0.5),fontsize=7,markerscale=2,frameon=False)
            fig.suptitle(names[m]+'   /   '+task+'   /   joint UMAP')
            fig.tight_layout();pdf.savefig(fig);plt.close(fig)
            print('UMAP',task,m)
    table(out/f'{task}_purity.csv',stats)

def contrasts():
    rows=[];deltas=[];p=src/'raw'
    with PdfPages(out/'calibration.pdf') as pdf:
        for key in ['Ace','KU','six','devices']:
            data=read(src/(key+'.csv'))
            for r in data:
                rows.append(r)
                base=next(q for q in data if q['task']==r['task'] and q['view']=='clean')
                a,b=[json.loads((p/(s['task']+'__'+s['view']+'.json')).read_text()) for s in [base,r]]
                for j,label in enumerate(a['labels']):
                    deltas.append(dict(task=r['task'],view=r['view'],label=label,n=sum(a['confusion'][j]),clean=a['recall'][j],recall=b['recall'][j],delta=b['recall'][j]-a['recall'][j]))
            for m in names:
                sets=[r for r in data if '_'+m in r['task']]
                fig,axes=plt.subplots(2,len(sets),figsize=(len(sets)*2.7,5),squeeze=False)
                for j,r in enumerate(sets):
                    a=json.loads((p/(r['task']+'__'+r['view']+'.json')).read_text())
                    cm=np.array(a['confusion'])
                    axes[0,j].grid(False);axes[0,j].imshow(cm/np.maximum(cm.sum(1,keepdims=True),1),vmin=0,vmax=1,cmap='Blues')
                    axes[0,j].set_title(r['task'].split('_')[-1]+'   '+r['view'])
                    ax=axes[1,j];ax.plot([0,1],[0,1],color='gray',ls='--')
                    ax.plot(*np.array(a['calibration'])[:,[3,2]].T,'.-')
                fig.suptitle(names[m]+' / '+key+'   |   true by predicted, accuracy by confidence')
                fig.tight_layout();pdf.savefig(fig);plt.close(fig)
    table(out/'scores.csv',rows);table(out/'recall.csv',deltas)
if __name__=='__main__':
    colorfig();contrasts()
    for task in ['six','devices']:projection(task)
