"""Aggregate-only charts. Local galleries are produced separately by atlas3."""
from collect3 import *
os.environ['MPLCONFIGDIR']=str(Path(os.environ['LAB_RUN_DIR'])/'mpl')
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
mpl.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','font.size':9,'axes.titlepad':10,'text.color':'#17324b','axes.labelcolor':'#334e68','axes.axisbelow':True,'legend.frameon':False})
colors=['#23466d','#b34032','#298075','#8d5997','#ca812a','#627585','#6c7829']
def axes(n,k,title,w=11,h=6):
    f,ax=plt.subplots(n,k,figsize=(w,h),layout='constrained',squeeze=False)
    f.suptitle(title,fontsize=15,weight='bold')
    return f,ax.ravel()
def heat(ax,data,title,center=False):
    a=data.to_numpy()*100
    rng=max(abs(np.nanmin(a)),abs(np.nanmax(a)),1.)
    im=ax.imshow(a,aspect='auto',cmap='RdBu' if center else 'GnBu',vmin=-rng if center else 0,vmax=rng if center else 100)
    ax.set_xticks(np.arange(len(data.columns)),data.columns,rotation=35,ha='right')
    ax.set_yticks(np.arange(len(data)),data.index)
    ax.set_title(title,loc='left')
    for (i,j),v in np.ndenumerate(a):
        if np.isfinite(v):
            rgb=im.cmap(im.norm(v))
            fg='white' if sum(rgb[:3])<1.55 else '#112837'
            ax.text(j,i,f'{v:+.1f}' if center else f'{v:.1f}',ha='center',va='center',fontsize=7.5,color=fg)
def save(f,dest,key):
    f.savefig(dest/(key+'.pdf'),bbox_inches='tight')
    plt.close(f)
def chart(dest,night=None):
    def table(name):return pd.read_csv(dest/(name+'.csv'))
    c=table('classification');s=table('segmentation_means')
    ms=EXTERNAL+(NEW if night else [])
    tag='E4' if night else 'E1'
    tasks=['KU','Ace8','HR','Cyto','MDS','EC','IDB']+list(CROSS)
    u=c[(c['mode'].isin(['full','zero']))&(c['head']=='linear')].pivot(index='model',columns='task',values='macro').reindex(index=ms,columns=tasks)
    st=['WB','WB3','S1','S2','KRD','ES','BBBC','BM49','S3','S4']
    v=s[(s.group=='all')&s['mode'].isin(['full_linear','zero_linear'])].pivot(index='model',columns='task',values='fg').reindex(index=ms,columns=st)
    f,a=axes(2,1,'Frozen encoders  /  fixed test splits',15,10 if night else 7)
    heat(a[0],u,'A    Classification   ·   macro F1 (%)    /    full & zero-shot linear')
    heat(a[1],v,'B    Segmentation   ·   foreground Dice (%)    /    WB 6 classes, WB3 and S1–2 3 classes, rest binary')
    save(f,dest,tag+'_overview')
    if night:
        f,a=axes(2,1,'4,000 updates  /  difference from B0 in percentage points',15,6)
        for ax,t,name in zip(a,[u,v],['Macro F1','Foreground Dice']):heat(ax,t.loc[NEW[1:]].subtract(t.loc['B0']),name,True)
        save(f,dest,'E4_delta')
        z=table('development')
        f,a=axes(2,2,'Development only  /  KU and WB validation • 4,000-step test fixed',12,7)
        for ax,key,label in zip(a,['KU','Ra','WB3','S1'],['KU-5   ·   macro F1','Raabin to KU-5   ·   macro F1','WB-3   ·   mIoU','Raabin to WB-3   ·   mIoU']):
            for i,m in enumerate(NEW):
                t=z[(z.model==m)&(z.kind=='dev')].sort_values('step')
                ax.plot(t.step,t[key]*100,color=colors[i],marker='o',label=m)
            ax.set(title=label,xlabel='Updates',ylabel='%',xticks=[0,1000,2000,3000,4000])
            ax.grid(alpha=.2)
        a[0].legend(ncol=3)
        save(f,dest,'E4_dev')
        train=next(R.glob('E3/*main/B0/steps.jsonl')).parents[1]
        f,a=axes(2,2,'Training history  /  means over 50 updates')
        history={}
        for i,m in enumerate(NEW):
            t=pd.read_json(train/m/'steps.jsonl',lines=True)
            t=t.groupby((t.step-1)//50).mean(numeric_only=True)
            history[m]=t
            for ax,key in zip(a,['loss','grad','cls_pp','patch_pp']):
                if key in t:ax.plot(t.step,t[key],label=m,color=colors[i])
                ax.set(title={'loss':'Total loss (objectives differ)','grad':'Gradient norm','cls_pp':'Effective CLS prototypes','patch_pp':'Effective patch prototypes'}[key],xlabel='Updates')
        a[0].legend(ncol=3)
        save(f,dest,'E3_training')
        f,a=axes(2,3,'Loss components  /  independent axes per run  •  50-update means',13,7)
        for m,ax in zip(NEW,a):
            t=history[m]
            for key,color in zip(['cls','patch','region'],colors):
                if key in t:ax.plot(t.step,t[key],label=key,color=color)
            ax.set(title=m,xlabel='Updates',ylabel='Loss')
            ax.legend(ncol=3)
        save(f,dest,'E3_losses')
        f,a=axes(1,2,'Prototype entropy  /  50-update means  •  V1 uses no prototype head',12,5)
        for ax,key,label in zip(a,['cls_entropy','patch_entropy'],['Image','Patch']):
            for i,m in enumerate(NEW):
                t=history[m]
                if key in t:ax.plot(t.step,t[key],color=colors[i],label=m)
            ax.set(title=label,xlabel='Updates',ylabel='Entropy (nats)')
            ax.legend(ncol=3)
        save(f,dest,'E3_entropy')
    else:
        q=table('linear_proto')
        f,a=axes(2,4,'Classification  /  linear (blue) and prototype (orange) macro F1 (%)',15,9)
        for ax,m in zip(a,ms):
            t=q[(q.model==m)&q['mode'].isin(['full','zero'])].set_index('task').reindex(tasks)
            y=np.arange(len(t))
            ax.hlines(y,t.proto*100,t.linear*100,color='#99aabb')
            ax.scatter(t.proto*100,y,color='#df8526',s=14)
            ax.scatter(t.linear*100,y,color='#306484',s=14)
            ax.set(yticks=y,yticklabels=tasks,xlim=(0,100),title=m)
            ax.invert_yaxis()
        a[-1].axis('off')
        save(f,dest,'E1_heads')
        z=table('cka')
        f,a=axes(1,1,'Matched images  /  layerwise linear CKA with DINOv2',10,3)
        heat(a[0],z[z.model=='BloomS'].pivot(index='dataset',columns='layer',values='cka'),'BloomS vs DINOv2   ·   CKA × 100')
        save(f,dest,'E1_cka')
    g=table('geometry')
    f,a=axes(2,2,'Patch diagnostics  /  training-only readouts, held-out images',13,8)
    for ax,key,title in zip(a,['rgb','match','coordinate','patch_rank_fraction'],['RGB readout R²','Spatial match','Position readout R²','Patch effective rank / maximum']):
        g.pivot(index='model',columns='dataset',values=key).reindex(ms).plot.bar(ax=ax,color=['#277b85','#db9258'],rot=30)
        ax.set(title=title,xlabel='');ax.grid(axis='y',alpha=.2)
    save(f,dest,tag+'_geometry')
    a=table('attributes')
    w=table('shift')
    full=w[w.view.isin(['HR1','MDS1','Ra1','D11']) & ~w.aligned]
    f,ax=axes(1,2 if night else 1,'Within-class readout and paired external staining',13 if night else 8,5)
    for i,m in enumerate(ms):
        t=a[(a.model==m)&a.cell.isin(['Lymphocyte','Monocyte'])&(a.attribute=='cytoplasm_colour')]
        z=full[(full.model==m)&(full['head']=='linear')&full.task.isin(['KU','Ace8','EC'])]
        x=z['drop'].mean()*100;y=t.accuracy.mean()*100
        detail=night and .5<=x<=3.1 and 69<=y<=75
        for j,axis in enumerate(ax):
            if j and not detail:continue
            axis.scatter(x,y,color=colors[i%7],s=42,marker='s' if m in NEW else 'o')
            if j or not detail:
                shift=(4,-13) if j and m in ['V5','V2'] else (4,5)
                axis.annotate(m,(x,y),xytext=shift,textcoords='offset points',fontsize=8)
    for axis in ax:
        axis.margins(.2);axis.grid(alpha=.2)
        axis.set(xlabel='Mean macro F1 loss under full OD transfer (points)')
    ax[0].set(ylabel='WB cytoplasm colour accuracy (%)   ·   lymphocytes & monocytes')
    if night:
        ax[0].add_patch(mpl.patches.Rectangle((.5,69),2.6,6,fill=False,color='#65758b',linestyle='--'))
        ax[0].set_title('All models   /   circles: external, squares: 4,000 steps')
        ax[1].set(xlim=(.5,3.1),ylim=(69,75),title='Detail of boxed region')
    save(f,dest,'E4_readout' if night else 'E2_readout')
    if not night:
        f,a=axes(1,2,'External basis replacement  /  mean paired drop across four donors (points)',11,4)
        for ax,h in zip(a,['linear','proto']):
            t=full[full['head']==h].pivot_table(index='model',columns='task',values='drop').reindex(ms)
            heat(ax,t,h+'   ·   F1 for classification, Dice for segmentation',True)
        save(f,dest,'E2_drops')
        g=table('shift_layers')
        f,a=axes(1,2,'Full OD transfer  /  384 paired windows per input stream',12,4.5)
        for i,m in enumerate(EXTERNAL):
            t=g[g.model==m].groupby('layer')[['cka','cos']].mean()
            if len(t):
                for ax,k in zip(a,['cka','cos']):
                    ax.plot(t.index,t[k],label=m,color=colors[i],marker='.')
                    ax.set(xlabel='Block',ylabel=k.upper(),xticks=range(1,13))
        a[0].legend(ncol=2)
        save(f,dest,'E2_layers')
        f,a=axes(1,2,'Unlabelled test statistics  /  classification diagnostic only',11,4)
        for ax,h in zip(a,['linear','proto']):
            t=w[w.view.isin(['HR1','MDS1','Ra1','D11']) & (w['head']==h) & w.task.isin(['KU','Ace8','EC'])]
            t.pivot_table(index='model',columns='aligned',values='metric').reindex(ms).mul(100).rename(columns={False:'OD',True:'aligned'}).plot.bar(ax=ax,color=['#5a7587','#c66a40'],rot=35)
            ax.set(title=h,ylabel='Macro F1 (%)',xlabel='')
        save(f,dest,'E2_alignment')
if __name__=='__main__':chart(Path(os.environ['LAB_RUN_DIR']),Path(sys.argv[1]) if len(sys.argv)>1 else None)
