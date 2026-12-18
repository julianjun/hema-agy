"""Numeric charts only in charts/. Image-level montages stay in the local run."""
from facts import *
os.environ['MPLCONFIGDIR']=str(out/'mpl')
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
from PIL import ImageFont
from concurrent.futures import ProcessPoolExecutor
mpl.rcParams.update({'font.family':['DejaVu Sans','Noto Sans CJK JP'],'pdf.fonttype':3,
    'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#93a1ac',
    'axes.titleweight':'bold','axes.titlepad':12,'axes.labelcolor':'#24374a','text.color':'#182d41',
    'xtick.color':'#36495b','ytick.color':'#36495b','legend.frameon':False,'axes.axisbelow':True})
colors=dict(zip(models,['#637488','#ac5032','#8767a8','#297d93','#192f4e','#b34428','#006faa','#007957','#9a4988']))
markers=dict(zip(models,'o^svDoh^s'))
def figgrid(r,c,title,w=12,h=5,**kw):
    f,ax=plt.subplots(r,c,figsize=(w,h),layout='constrained',**kw)
    f.suptitle(title,fontsize=16,fontweight='bold')
    return f,ax
def output(f,name):
    f.savefig(out/(name+'.pdf'))
    plt.close(f)
def line(ax,title,key,ms=new,devplot=False):
    for m in ms:
        z=dev[dev.model==m] if devplot else logs[m]
        z=z[['step',key]].dropna()
        if len(z)>100:z=z.groupby((z.step-1)//50).mean()
        ax.plot(z.step,z[key]*(100 if devplot else 1),label=m,color=colors[m],marker=markers[m] if devplot else None,lw=1.8)
    ax.set(title=title,xlabel='更新步',xticks=[0,1000,2000,3000,4000])
    ax.grid(axis='y',alpha=.35)
    ax.legend(ncol=3,fontsize=9)
def dynamics():
    f,ax=figgrid(1,2,'开发集 · 同一初始权重，5 个固定检查点')
    line(ax[0],'三库线性分类 · 宏 F1 (%)','linear',devplot=True)
    line(ax[1],'两库原型分割 · mIoU (%)','seg',devplot=True)
    output(f,'validation')
    f,axs=figgrid(2,2,'训练轨迹 · 每 50 步均值，M4 使用独立目标',h=8)
    line(axs[0,0],'总损失','loss',new[:-1])
    line(axs[0,1],'裁剪前梯度范数','grad')
    line(axs[1,0],'M3 · 空间相似度矩阵均方误差','gram',['M3'])
    line(axs[1,1],'M4 · 总损失','loss',['M4'])
    output(f,'training')
    f,axs=figgrid(1,2,'掩码与可见位置 · 统一取首步及每 50 步记录')
    for ax,k,t in zip(axs,['masked','visible'],['被遮挡位置','可见位置']):
        for m in ['B0','M2']:
            z=logs[m]
            z=z[(z.step%50==0)|(z.step==1)]
            ax.plot(z.step,z[k],color=colors[m],label=m,marker=markers[m],markersize=3,markevery=5)
        ax.grid(axis='y',alpha=.3);ax.set(title=t,xlabel='更新步',ylabel='交叉熵')
        ax.legend()
    output(f,'tokens')
    f,axs=figgrid(2,2,'M4 · 训练投影头，按视图计算完整批量的编码率',h=7)
    for ax,k,t in zip(axs.flat,['rate','rank_fraction','condition','ratio'],['编码率','有效秩 / 256','加单位阵后的条件数','编码率项 / 对齐项梯度范数']):
        line(ax,t,k,['M4'])
    output(f,'rate')
def profile():
    f=plt.figure(figsize=(16,8.4),layout='constrained')
    gs=f.add_gridspec(2,4,width_ratios=[1,1,1,1.3])
    f.suptitle('同口径六轴 · 12 项分类、13 项分割、28 个分割迁移方向',fontsize=16,fontweight='bold')
    theta=np.linspace(0,2*np.pi,6,endpoint=False)
    for i,m in enumerate(new+['B0']):
        ax=f.add_subplot(gs[i//3,i%3],projection='polar')
        ax.set_theta_offset(np.pi/2);ax.set_theta_direction(-1)
        ax.set_xticks(theta,['分类全量','分类 0','分类 5','分割全量','分割 0','分割 5'],fontsize=8)
        ax.set_ylim(0,100);ax.set_yticks([25,50,75,100],['','50','','100'],fontsize=7)
        ax.set_title(m if i<5 else '外部参照',color=colors[m],pad=17)
        for j,n in enumerate((['DINOv2','BloomS',m] if i<5 else ['RedDino','DINOv3'])):
            y=main.loc[n,['C','C0','C5','S','S0','S5']].values*100
            ax.plot(np.r_[theta,0],np.r_[y,y[0]],color=colors[n],ls=['--',':','-'][j],lw=2,label=n)
        if i in (1,5):ax.legend(loc='lower center',bbox_to_anchor=(.5,-.30),ncol=2,fontsize=8)
    ax=f.add_subplot(gs[:,3])
    ax.barh(models,main.tri*100,color=[colors[k] for k in models])
    ax.set(title='四库三类 · 12 方向',xlim=(0,100),xlabel='跨库 mIoU (%)')
    ax.invert_yaxis()
    ax.bar_label(ax.containers[0],fmt='%.2f',padding=4)
    output(f,'radar')
def directions():
    with PdfPages(out/'directions.pdf') as pdf:
        for group in [new,old]:
            f,axs=figgrid(1,len(group),'六库 30 方向 · 圆点为线性头，三角为余弦 1-NN',w=15,h=10,sharey=True)
            for ax,m in zip(axs,group):
                d=x[(x.model==m)&(x.kind=='cross')].pivot(index=['source','target'],columns='probe',values='macro_f1')*100
                y=np.arange(len(d))
                ax.hlines(y,d.linear,d['1nn'],color='#96a6ae',lw=1.5)
                ax.scatter(d.linear,y,color='#006297',s=24)
                ax.scatter(d['1nn'],y,color='#b6421d',marker='^',s=25)
                ax.set(yticks=y,yticklabels=[f'{i} → {j}' for i,j in d.index],xlim=(0,101),ylim=(29.8,-.8),title=m,xlabel='宏 F1 (%)')
                ax.grid(axis='x',alpha=.25)
                for i in range(5,30,5):ax.axhline(i-.5,c='#ccd5db',lw=.7)
            pdf.savefig(f);plt.close(f)
def scatter():
    f,axs=figgrid(2,2,'颜色变化与属性读出 · 每个点代表一个模型',h=8)
    for ax,u,v,xlab,ylab in [
        (axs[0,0],-perturb.jitter,perturb.cond,'WB 强抖动下降 (点)','类内胞质颜色 F1 (%)'),
        (axs[0,1],-perturb.od,perturb.gray,'WB 远端 AML 重染下降 (点)','原色减灰度 mIoU (点)'),
        (axs[1,0],perturb.source,-perturb.ace,'六库来源 F1 (%)','Ace 嗜酸召回下降 (点)'),
        (axs[1,1],perturb.drift,attrtab.granule_colour,'WB 强抖动余弦漂移 × 100','颗粒颜色 F1 (%)')]:
        for m in models:
            ax.scatter(100*u[m],100*v[m],marker=markers[m],s=55,color=colors[m],label=m)
        ax.grid(alpha=.22);ax.set(xlabel=xlab,ylabel=ylab)
    f.legend(*axs[0,0].get_legend_handles_labels(),loc='outside lower center',ncol=9)
    output(f,'color')
def geometry():
    f,axs=figgrid(1,3,'六库 1,890 张 · 全局特征谱和局部特征相似度',w=14,h=5)
    mats={}
    for m in models:
        data=np.load(night/m/'extra/geometry.npz')
        sigma=data['six_spectrum']
        axs[0].plot(np.arange(1,385),sigma/sigma.sum(),color=colors[m],label=m,ls='--' if m in old else '-')
        mats[m]=np.nanmean(data['region'],axis=0)
    axs[0].set(yscale='log',title='归一化奇异值 · 对数轴',xlabel='序号')
    axs[0].legend(ncol=2,fontsize=8)
    for ax,k,t in zip(axs[1:],['rank','cos'],['有效秩 / 384 (%)','图块与全局向量的余弦']):
        y=g[g.pool=='six'].set_index('model').loc[models,k]*(100/384 if k=='rank' else 1)
        ax.barh(models,y,color=[colors[m] for m in models])
        ax.set(title=t,xlim=(0,100 if k=='rank' else 1));ax.invert_yaxis()
        ax.bar_label(ax.containers[0],fmt='%.2f',padding=3)
    with PdfPages(out/'geometry.pdf') as pdf:
        pdf.savefig(f);plt.close(f)
        f,axs=figgrid(3,3,'WB 测试集 512 张 · 分区图块余弦均值，排除同一图块自比',w=10,h=10)
        for ax,m in zip(axs.flat,models):
            v=mats[m];im=ax.imshow(v,vmin=0,vmax=1,cmap='Blues')
            for i,j in np.ndindex(3,3):ax.text(j,i,f'{v[i,j]:.3f}',color='white' if v[i,j]>.62 else '#132942',ha='center',va='center')
            ax.set(title=m,xticks=range(3),yticks=range(3),xticklabels=['背景','胞质','细胞核'],yticklabels=['背景','胞质','细胞核'])
        f.colorbar(im,ax=axs,shrink=.7)
        pdf.savefig(f);plt.close(f)
def dx(m):
    b=night/m
    with PdfPages(out/f'{m}_classes.pdf') as pdf:
        for p in sorted((b/'cpu').glob('*/full_linear_0.json')):
            meta=read(p)
            names=meta['labels'];cm=np.array(meta['confusion'])
            f,ax=figgrid(1,2,p.parent.name+' · 全量线性头',w=14,h=7)
            im=ax[0].imshow(cm/cm.sum(1,keepdims=True).clip(1),vmin=0,vmax=1,cmap='Blues')
            ax[0].set(xticks=range(len(names)),yticks=range(len(names)),xticklabels=names,yticklabels=names,xlabel='预测',ylabel='实际')
            ax[0].tick_params(axis='both',labelsize=7);ax[0].tick_params(axis='x',rotation=90)
            f.colorbar(im,ax=ax[0],shrink=.6)
            i,n,acc,conf=np.array(meta['calibration']).T
            ax[1].plot([0,1],[0,1],ls='--',color='grey')
            ax[1].scatter(conf,acc,s=18+130*n/n.sum(),color=colors[m])
            ax[1].set(xlabel='预测置信度',ylabel='实测正确率',xlim=(0,1.02),ylim=(0,1.02),aspect='equal')
            pdf.savefig(f);plt.close(f)
    z=np.load(b/'extra/geometry.npz')['six_cls']
    u,sigma,_=np.linalg.svd(z-z.mean(0),full_matrices=False)
    proj=u[:,:2]*sigma[:2]
    df=csv(b/'hue/six_manifest.csv')
    df=df[df.split=='train'].sort_values('dataset',kind='stable').reset_index(drop=True)
    r=csv(b/'extra/geometry.csv').iloc[:len(df)]
    assert np.array_equal(df[['dataset','index']].values,r[['dataset','index']].values)
    f,axs=figgrid(1,2,m+' · 六库平衡抽样的前两个主成分',w=12,h=6)
    for ax,key in zip(axs,['label','dataset']):
        for i,(name,t) in enumerate(df.groupby(key)):
            ax.scatter(*proj[t.index].T,marker='os^DvP'[i],label=name,alpha=.55,s=8)
        ax.legend(fontsize=8);ax.set(xlabel='PC1',ylabel='PC2')
    output(f,m+'_projection')
if __name__=='__main__':
    with ProcessPoolExecutor(6) as pp:
        jobs=[pp.submit(fn) for fn in [dynamics,profile,directions,scatter,geometry]]+[pp.submit(dx,m) for m in new]
        for j in jobs:j.result()
