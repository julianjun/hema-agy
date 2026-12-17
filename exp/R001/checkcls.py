"""Check coverage and confusion totals; export calibration diagrams and local panels."""
from summary import *
from matrix import data
def check_one(p,mode):
    manifest=[]
    rows=read(p)
    pairs={}
    if mode==4:
        sp=json.loads((p.parent/'support.json').read_text())
    for r in rows:
        if mode==1:
            key=f"{r['target']}__{r['variant']}__{r['probe']}"
        else:key=f"{r['mode']}_{r['head']}_{r['seed']}"
        info=json.loads((p.parent/(key+'.json')).read_text())
        with gzip.open(p.parent/(key+'.csv.gz'),'rt') as f:
            z=np.loadtxt(f,delimiter=',',skiprows=1)
        idx,y,pred,conf,loss=z.T
        cm=np.array(info['confusion'])
        assert len(idx)==int(r['n'])==len(set(idx))
        assert np.array_equal(cm,confusion_matrix(y,pred,labels=np.arange(len(cm))))
        assert abs((pred==y).mean()-float(r['accuracy']))<1e-7
        assert abs(np.nanmean(metrics(torch.tensor(cm))[1].numpy())-float(r['macro_f1']))<1e-5
        if mode==4:
            which=r['mode']
            if which in ['full5','paired5']:
                k=which+'_'+r['seed']
                assert len(sp[k])==len(cm)*5 and not set(idx)&set(sp[k])
            group={'paired5':'zero','full5':'full'}.get(which,which)
        else:group=r['target']
        assert np.array_equal(pairs.setdefault(group,z[:,:2]),z[:,:2])
        manifest.append(dict(task=p.parent.name,file=key,n=len(idx)))
    print('verified',p.parent.name,len(rows))
    return manifest

def files(src,mode):
    return sorted(src.glob('*/'+('scores.csv' if mode==1 else 'results.csv')))

def check(src,mode):
    manifest=[row for p in files(src,mode) for row in check_one(p,mode)]
    table(out/'verified.csv',manifest)
    print('verified records',len(manifest),sum(r['n'] for r in manifest))
def plot_chunk(paths,mode,name):
    with PdfPages(out/name) as pdf:
        for p in paths:
            rows=read(p)
            if mode==1:
                cases=[f"{r['target']}__clean__linear" for r in rows if r['variant']=='clean' and r['probe']=='linear']
            else:cases=['full_linear_0','zero_linear_0','paired5_linear_17','paired5_proto_17','full5_linear_17']
            fig,axes=plt.subplots(2,len(cases),figsize=(len(cases)*2.6,5.6))
            for j,key in enumerate(cases):
                a=json.loads((p.parent/(key+'.json')).read_text())
                cm=np.asarray(a['confusion'])
                axes[0,j].grid(False);axes[0,j].imshow(cm/np.maximum(cm.sum(1,keepdims=True),1),cmap='Blues',vmin=0,vmax=1)
                axes[0,j].set_title(key.split('__')[0],fontsize=8)
                ax=axes[1,j];ax.plot([0,1],[0,1],'--',color='gray')
                ax.plot(*np.array(a['calibration'])[:,[3,2]].T,'.-',color=palette[0])
                ax.set_xlabel('Confidence')
            axes[0,0].set_ylabel('Actual class');axes[1,0].set_ylabel('Accuracy')
            fig.suptitle(p.parent.name+'   /   normalized confusion & reliability')
            fig.tight_layout();pdf.savefig(fig);plt.close(fig)

def chartcls(src,mode):
    plot_chunk(files(src,mode),mode,'calibration.pdf')
def showerrors(src):
    torch.cuda.set_device(0)
    for m in models[:5]:
        for d in six+devices:
            p=src/f'{m}_{d}'
            items=[]
            for t in assigned(d):
                with gzip.open(p/f'{t}__clean__linear.csv.gz','rt') as f:
                    z=np.loadtxt(f,delimiter=',',skiprows=1)
                for i,y,pred,conf,loss in z:
                    items.append((float(loss),t,int(i),int(y),int(pred)))
            items.sort()
            for name,rows in [('best',items[:16]),('worst',[x for x in reversed(items) if x[3]!=x[4]][:16])]:
                lines=[]
                for _,t,i,y,pred in rows:
                    x=get(t,[i])
                    lines.append([(x[0].cpu().numpy(),f'{t} {i} {y}>{pred}')]
                        +[(paint(x,d,method)[0].cpu().numpy(),method+' to '+d) for method in ['lab','snmf']])
                if lines:grid(out/f'{m}_{d}_{name}.png',lines,144)
if __name__=='__main__':
    mode=int(os.environ['LAB_EXP'][1])
    src=find('E1','matrix') if mode==1 else find('E4','classification')
    check(src,mode);chartcls(src,mode)
    if mode==1:showerrors(src)
