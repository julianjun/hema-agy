"""Verify the frozen E2 sweep, join shared distances and render aggregate-only figures."""
import os,sys,json,gzip,csv,math
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
out=Path(os.environ['LAB_RUN_DIR'])
os.environ['MPLCONFIGDIR']=str(out/'mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,
                     'axes.grid':True,'grid.alpha':.2,'axes.axisbelow':True})
names={'BloomS':'DinoBloom-S','BloomB':'DinoBloom-B','DINOv2':'DINOv2-S','DINOv3':'DINOv3-S','RedDino':'RedDino-S'}
palette=['#0c6382','#f08320','#5c904a','#75429a','#bd315a']
tasks={('Ace','five'):('Acevedo / 5',3099),('KU','label'):('KU-Optofil / 13',5765),
       ('KU','five'):('KU-Optofil / 5',4898),('WB','seg'):('WBCAtt Plus',3099),('RG','seg'):('Raabin GT',188)}
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
def write(p,rows):
    with open(out/p,'w',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader();w.writerows(rows)
def main(src):
    data={};w2={};groups=[];verify=[];logs=[]
    for m in names:
        for d in ['Ace','KU','RG','WB']:
            p=src/f'{m}_{d}'
            assert (p/'done').is_file(),p
            sp=json.loads((p/'split.json').read_text())
            assert not set(sp['fit_pool']).intersection(sp['query'])
            for r in read(p/'scores.csv'):
                t,v=r['task'],r['view']
                assert int(r['n'])==tasks[d,t][1]
                assert (m,d,t,v) not in data
                assert all(np.isfinite(float(x)) for x in list(r.values())[4:])
                data[m,d,t,v]=r
                if m=='BloomS':w2[d,t,v]=r['w2']
            for r in read(p/'groups.csv'):
                groups.append(dict(model=m,dataset=d,**r))
            for file in p.glob('*.json'):
                a=json.loads(file.read_text())
                if 'sweep' in a:
                    for row in a['sweep']:
                        logs.append(dict(model=m,dataset=d,task=file.stem,selected=int(row['C']==a['selected']),**row))
            counts=Counter()
            seen=defaultdict(set)
            correct=Counter()
            with gzip.open(p/'per_sample.csv.gz','rt') as f:
                header=next(f)
                for line in f:
                    i,t,v,y,pred,conf,loss,dist,mae,flip,drift,area,dice,nuc,cyt=line.rstrip().split(',')
                    counts[t,v]+=1;seen[t,v].add(i)
                    if t!='seg':correct[t,v]+=int(y==pred)
                    assert math.isfinite(float(loss)) and 0<=float(conf)<=1.000001
                    if v=='clean':assert float(flip)==0 and float(mae)==0
            for (t,v),c in counts.items():
                r=data[m,d,t,v]
                assert c==len(seen[t,v])==int(r['n']) and seen[t,v]==seen[t,'clean']
                if t!='seg':assert abs(correct[t,v]/c-float(r['accuracy']))<1e-7
            assert len(counts)==56*(2 if d=='KU' else 1)
            verify.append(dict(model=m,dataset=d,rows=sum(counts.values()),tasks_x_views=len(counts)))
            print('verified',m,d,sum(counts.values()))
    assert len(data)==1400
    for (m,d,t,v),r in data.items():
        r['w2']=w2[d,t,v]
        score='miou' if t=='seg' else 'macro_f1'
        r['drop_clean_pp']=100*(float(data[m,d,t,'clean'][score])-float(r[score]))
        r['drop_recon_pp']=100*(float(data[m,d,t,'recon'][score])-float(r[score]))
    write('scores.csv',list(data.values()))
    write('groups.csv',groups);write('validation.csv',logs);write('verified.csv',verify)
    print('samples',sum(a['rows'] for a in verify))
    print('selected at cap',[r for r in logs if r['selected'] and r['n_iter']==1000])
    for d,t in tasks:
        measure='miou' if t=='seg' else 'macro_f1'
        for m in names:
            print(d,t,m,*(round(100*float(data[m,d,t,v][measure]),3) for v in
                  ['clean','recon','D1_1.0','Raabin_1.0','AML_1.0','all_0.4','all_1.8','jitter_2.0','gray','solar']))
    draw(data,groups,src,logs)
def paths():
    for d in ('D1','Raabin','AML'):
        yield d,['recon']+[f'{d}_{i/5}' for i in range(1,6)]
    for a in ['all','blue','eosin','azure']:
        yield a+' lighter',['recon']+[f'{a}_{s}' for s in [.85,.7,.55,.4]]
        yield a+' darker',['recon']+[f'{a}_{s}' for s in [1.15,1.3,1.5,1.8]]
    yield 'Jitter',['clean']+[f'jitter_{s}' for s in [.25,.5,1.,1.5,2.]]
def draw(data,groups,src,logs):
    def curves(ax,d,t,key,vlist,ylabel):
        for m,c in zip(names,palette):
            rs=[data[m,d,t,v] for v in vlist]
            x=[float(r['w2']) for r in rs]
            y=[100*float(r[key]) for r in rs]
            ax.plot(x,y,'o-',ms=3,lw=1.45,color=c,label=names[m])
        ax.set_title(ylabel,loc='left',weight='bold')
        ax.set_ylim(-2,102)
    with PdfPages(out/'paired_curves.pdf') as pdf:
        for (d,t),(title,n) in tasks.items():
            key='miou' if t=='seg' else 'macro_f1'
            fig,axes=plt.subplots(3,4,figsize=(14,8.8),sharey=True)
            for ax,(label,vs) in zip(axes.flat,paths()):curves(ax,d,t,key,vs,label)
            fig.suptitle(f'{title}    |    n = {n:,}    |    {key} (%)',x=.055,ha='left',fontsize=15,weight='bold')
            fig.legend(*axes.flat[0].get_legend_handles_labels(),loc='upper right',ncol=5,frameon=False)
            fig.supxlabel('Mean paired Lab W2 (64 pixels per image)   /   physical axes start at reconstruction, jitter starts at clean',fontsize=10)
            fig.tight_layout(rect=(.02,.04,1,.94),h_pad=2)
            pdf.savefig(fig);plt.close(fig)
        fig,axes=plt.subplots(2,3,figsize=(13,7))
        for ax,((d,t),(title,n)) in zip(axes.flat,tasks.items()):
            key='miou' if t=='seg' else 'macro_f1'
            for m,c in zip(names,palette):
                ax.scatter(range(4),[100*float(data[m,d,t,v][key]) for v in ['clean','recon','gray','solar']],s=32,color=c,label=names[m],alpha=.85)
            ax.set_xticks(range(4),['Clean','Recon','Gray','Solar'])
            ax.set_ylim(-2,102);ax.set_title(title+'    '+key+' (%)',loc='left')
        axes.flat[-1].axis('off')
        axes.flat[-1].legend(*axes.flat[0].get_legend_handles_labels(),loc='center',frameon=False)
        fig.tight_layout();pdf.savefig(fig);plt.close(fig)
    with PdfPages(out/'class_curves.pdf') as pdf:
        lookup={(r['model'],r['dataset'],r.get('task','seg'),r['label'],r['view']):r for r in groups}
        for d,t in tasks:
            labels=sorted({k[3] for k in lookup if k[1:3]==(d,t)})
            for label in labels:
                fig,axes=plt.subplots(3,4,figsize=(13,8),sharey=True)
                key='dice' if t=='seg' else 'f1'
                for ax,(title,vs) in zip(axes.flat,paths()):
                    for m,c in zip(names,palette):
                        ax.plot([float(data[m,d,t,v]['w2']) for v in vs],
                                [100*float(lookup[m,d,t,label,v][key]) for v in vs],'.-',color=c,label=names[m])
                    ax.set_ylim(-2,102);ax.set_title(title,loc='left')
                fig.suptitle(f'{tasks[d,t][0]}   |   {label}   |   {key} (%)',x=.05,ha='left',fontsize=13)
                fig.legend(*axes.flat[0].get_legend_handles_labels(),loc='upper right',ncol=5,frameon=False)
                fig.supxlabel('Mean paired Lab W2 for the evaluation set',fontsize=10)
                fig.tight_layout(rect=(.01,.04,1,.94));pdf.savefig(fig);plt.close(fig)
    diagnostics(src,logs)

def diagnostics(src,logs):
    with PdfPages(out/'diagnostics.pdf') as pdf:
        for d,t in tasks:
            title=tasks[d,t][0]
            if t=='seg':
                fig,axes=plt.subplots(2,5,figsize=(15,6))
                for i,m in enumerate(names):
                    a=json.loads((src/f'{m}_{d}/head.json').read_text())
                    for j,s in enumerate(np.array(a['curve']).reshape(6,-1,5)):
                        label=f'{s[0,0]:g} / {s[0,1]:g}'
                        axes[0,i].plot(s[:,2]+1,s[:,3],label=label)
                        axes[1,i].plot(s[:,2]+1,s[:,4])
                    axes[0,i].set_title(names[m]);axes[1,i].set_xlabel('Epoch')
                axes[0,0].set_ylabel('Train loss');axes[1,0].set_ylabel('Validation mIoU')
                fig.suptitle(title+'    |    Learning rate / weight decay')
                fig.legend(*axes[0,0].get_legend_handles_labels(),ncol=6,loc='lower center',frameon=False)
                fig.tight_layout(rect=(0,.08,1,.95));pdf.savefig(fig);plt.close(fig)
                continue
            fig,axes=plt.subplots(1,5,figsize=(15,3.9))
            for i,m in enumerate(names):
                a=[r for r in logs if (r['model'],r['dataset'],r['task'])==(m,d,t)]
                for key in ('train','val'):
                    axes[i].semilogx([r['C'] for r in a],[r[key] for r in a],'.-',label=key)
                axes[i].set_title(names[m]);axes[i].set_xlabel('C')
            axes[0].set_ylabel('Macro-F1');axes[0].legend()
            fig.suptitle(title+'   |   Regularization sweep')
            fig.tight_layout(rect=(0,0,1,.93));pdf.savefig(fig);plt.close(fig)
            for m in names:
                p=src/f'{m}_{d}'
                cal=read(p/'calibration.csv');cm=read(p/'confusion.csv')
                for vs in [['clean','recon','D1_1.0','Raabin_1.0','AML_1.0'],['all_0.4','all_1.8','jitter_2.0','gray','solar']]:
                    fig,axes=plt.subplots(2,5,figsize=(16,7))
                    for i,v in enumerate(vs):
                        a=[r for r in cal if r['task']==t and r['view']==v]
                        axes[0,i].plot([0,1],[0,1],ls='--',color='gray')
                        axes[0,i].plot([float(r['confidence']) for r in a],[float(r['accuracy']) for r in a],'.-',color=palette[0])
                        axes[0,i].set_title(v);axes[0,i].set_xlabel('Confidence')
                        a=[r for r in cm if r['task']==t and r['view']==v]
                        labels=list(dict.fromkeys(r['true'] for r in a))
                        mat=np.array([int(r['count']) for r in a]).reshape(len(labels),-1)
                        ax=axes[1,i];ax.grid(False)
                        ax.imshow(mat/np.maximum(1,mat.sum(1,keepdims=True)),vmin=0,vmax=1,cmap='Blues')
                        ax.set_xticks(range(len(labels)),range(len(labels)))
                        ax.set_yticks(range(len(labels)),labels if i==0 else range(len(labels)))
                        ax.set_xlabel('Predicted class')
                    axes[0,0].set_ylabel('Accuracy');axes[1,0].set_ylabel('True class')
                    fig.suptitle(f'{title}    |    {names[m]}    |    Reliability and row-normalized confusion (white 0 to blue 1)')
                    fig.tight_layout(rect=(0,0,1,.95));pdf.savefig(fig);plt.close(fig)
if __name__=='__main__':
    main(Path(sys.argv[1]))
