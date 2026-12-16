"""Render only paired contrasts from a registered experiment. No images or row-level inputs."""
import argparse
import csv

from pathlib import Path
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.ticker import MaxNLocator

TITLE = {
    1: ('换库后，图块平均和整图摘要相差多少？', '图块平均减末层整图。两条跨库路线的训练来源不同。'),
    2: ('图块平均能改善细微形态判断吗？', '图块平均减末层整图。单核细胞子群取自属性测试集。'),
    3: ('换相机后，图块平均相对整图的优势变了吗？', '差值为图块平均减整图。变化为重拍相机与标注相机的差值之差。'),
    4: ('同一套权重，换层后能多认对多少？', '各行减末层整图。单层与连续四层分开比较。'),
    5: ('处理高范数图块能改善分类吗？', '每组先比较软降权和普通平均，再比较两种等量删除，最后直接与整图摘要比较。'),
    6: ('同一批病例，换细胞读出能提高多少？', '各行只换细胞读出。病例取平均和按注意力汇总分别比较。'),
    7: ('让模型挑图块，能超过整图分类器吗？', '四查询与同参数两层头对比，单查询与线性头对比。单查询比线性头多768个参数。'),
    8: ('把细胞分成三组，比整图和随机分组更好吗？', '各行均用同一病例汇总器。正值表示按图块特征分组得分更高。'),
}
CASES = [('sidhom','Sidhom · 亚型跨库'),('caito','cAItomorph · 跨库'),('haemo','Haemorasis · 库内'),('bm49','骨髓七类 · 库内')]
def items(j):
    if j==1:
        return [(lab,'patch - cls',t) for t,lab in [
            ('five_ku','KU 同库 · 五类'),('five_wbc','WBCBench 跨库 · 五类'),
            ('six_ku','KU 同库 · 加杆状核'),('six_wbc','WBCBench 跨库 · 加杆状核'),
            ('matek','Acevedo 共同留出 · 五类')]]
    if j==2:
        return [(lab,'patch - cls',t) for t,lab in [
            ('cyto','CytologIA · 二十三类'),('att_macro','十一项属性平均'),
            ('att_nucleus_shape','核形'),('att_cytoplasm_vacuole','空泡'),
            ('att_cytoplasm_vacuole_mono','单核细胞内 · 空泡'),('att_chromatin_density_mono','单核细胞内 · 染色质')]]
    if j==3:
        return [(lab,'patch - cls',t) for t,lab in [
            ('camera_C2','标注相机'),('camera_C1','重拍相机'),('camera_shift','同细胞 · 差距变化'),
            ('view_shift','视野参照 · 差距变化')]]
    if j==4:
        cases=[('five_wbc','外周血跨库'),('bone','骨髓跨库')]
        contrasts=[('last4 - cls','连续四层平均'),('L6 - cls','第六层'),('L9 - cls','第九层'),('L11 - cls','第十一层'),('learned - cls','学习层权重')]
    if j==5:
        cases=[('five_wbc','外周血跨库'),('five_ku','外周血同库'),('bone','骨髓跨库')]
        contrasts=[('soft - patch','降权减全图平均'),('trim - random','去异常减随机删'),('soft - cls','降权减整图摘要')]
    if j==6:
        cases=CASES
        contrasts=[('patch_avg - cls_avg','平均汇总，换图块平均'),('last4_avg - cls_avg','平均汇总，换四层平均'),
                   ('patch_ab - cls_ab','注意力，换图块平均'),('last4_ab - cls_ab','注意力，换四层平均')]
    if j==7:
        cases=[('five_wbc','外周血跨库'),('att_macro','十一项属性'),('cyto','二十三类')]
        contrasts=[('ep - mlp','四查询减同参头'),('single - cls','单查询减线性头')]
    if j==8:
        cases=CASES
        contrasts=[('sphere - cls','减末层整图'),('sphere - even','减随机等分'),('sphere - shuffle','减同组大小打乱')]
    return [(name+'    '+label,term,t) for t,name in cases for term,label in contrasts]

def render(j,dr):
    with (dr/'contrasts.csv').open() as fh:
        measures={(r['task'],r['contrast']):r for r in csv.DictReader(fh)}
    vals=[]
    for name,term,task in items(j):
        r=measures[task,term]
        assert int(r['bootstrap'])==1000
        vals.append((name,*(float(r[k]) for k in ('diff_pp','low_pp','high_pp'))))
    title,subtitle=TITLE[j]
    regular=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
    bold=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
    dark='#142D43'
    muted='#4F6376'
    ht=2.38+.43*len(vals)
    fig=plt.figure(figsize=(12,ht),facecolor='white')
    def txt(x,y,s,size=11,color=dark,b=False,align='left'):
        fig.text(x,y/ht,s,fontsize=size,color=color,fontproperties=bold if b else regular,va='center',ha=align)
    txt(.035,ht-.24,f'T036     /     {j:02d}      •      DinoBloom-B',10,'#166F70',True)
    txt(.035,ht-.61,title,17,b=True)
    txt(.035,ht-.98,subtitle,10,muted)
    txt(.035,ht-1.34,'任务与对照',10,muted,True)
    txt(.576,ht-1.34,'平衡准确率差值（百分点）',10,muted,True,'center')
    txt(.966,ht-1.34,'差值   [95% 配对区间]',10,muted,True,'right')
    ax=fig.add_axes([.41,.86/ht,.33,.43*len(vals)/ht])
    span=max(1.,max(max(abs(a),abs(b)) for _,_,a,b in vals))*1.08
    ax.set_xlim(-span,span)
    ax.set_ylim(-.5,len(vals)-.5)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5,symmetric=True))
    ax.set_yticks([])
    ax.tick_params(axis='x',colors=muted,length=0,labelsize=9,pad=6)
    for spine in ax.spines.values():spine.set_visible(False)
    ax.grid(axis='x',color='#DFE8EE',lw=.75)
    ax.axvline(0,color='#718499',lw=1.2,zorder=2)
    for i,(name,v,lo,hi) in enumerate(vals):
        row=len(vals)-1-i
        y=.86+(row+.5)*.43
        col='#117770' if v>0 else '#AE4C23' if v<0 else muted
        ax.plot([lo,hi],[row,row],color=col,lw=2.4,solid_capstyle='round',zorder=3)
        ax.scatter([v],[row],s=59,color=col,edgecolor='white',lw=1,zorder=4)
        txt(.035,y,name,10.6)
        txt(.966,y,f'{v:+.2f}    [{lo:+.2f}, {hi:+.2f}]',10.5,col,True,'right')
    txt(.035,.22,'按患者、送检样本或原图配对重抽 1,000 次。区间未作多重校正，仅反映固定训练结果的抽样波动。',9.5,muted)
    fig.savefig(dr/'paired-differences.png',dpi=130)
    plt.close(fig)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('card',type=int,choices=range(1,9))
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    render(args.card,args.directory)
