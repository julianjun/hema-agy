"""Display the paired results for the only backbone meeting the activation rule in T038."""
import os,json,csv,sys
from pathlib import Path
from tables import plt,read,LABELS
src=Path(sys.argv[1]);out=Path(os.environ['RH_EXP_DIR'])
assert src.name.startswith('EXP-116-')
records=read(src/'scores.csv')
picked=[r['model'] for r in records if r['task']=='calibration' and int(r['neurons'])]
assert len(picked)==1
ref=picked[0];m=ref+'_shift'
ix={(r['model'],r['task'],r['metric']):r for r in records}
diff={(r['task'],r['metric']):r for r in read(src/'paired.csv') if r['model']==m and r['ref']==ref}
lines=[('att','pib','白细胞落框率'),('att','inmask','白细胞落掩膜率'),('att.12.linear','mIoU','核质分割 mIoU'),
       ('bm','pib','骨髓落框率'),('bm','inmask','骨髓落掩膜率'),('bm.12.linear','mIoU','骨髓前景 mIoU'),
       ('bm.12.linear','recall','骨髓中心召回率'),('bm.12.linear','centerAP','骨髓中心 AP')]
def val(a,t,k):return float(ix[a,t,k]['value'])*100
def count(a,t):return int(ix[a,t+'.raw','150_rate']['n'])
plt.rcParams['font.family']=['Noto Sans CJK JP','DejaVu Sans']
fig=plt.figure(figsize=(11.8,6.45),facecolor='#fafaf8')
def text(x,y,s,size=11,col='#203646',align='left',bold=False):
    fig.text(x,y,s,fontsize=size,color=col,ha=align,va='center',weight='bold' if bold else 'normal')
text(.04,.935,LABELS[ref]+'  ·  神经元重定向前后，同一读出头的表现',17,bold=True)
text(.04,.864,'归一化前范数超过 150 的图块数     白细胞裁图  %d → %d        骨髓视野  %d → %d'%
     (count(ref,'att'),count(m,'att'),count(ref,'bm'),count(m,'bm')),12)
ax=fig.add_axes([.445,.202,.263,.544],facecolor='#fafaf8')
ax.axvline(0,color='#70868e',lw=1)
ax.set_xlim(-2,6);ax.set_ylim(7.5,-.5)
ax.set_yticks([]);ax.set_xticks([-2,0,2,4,6]);ax.tick_params(axis='x',length=0,labelcolor='#527080')
for spine in ax.spines.values():spine.set_visible(False)
for x,s,align in [(.04,'指标','left'),(.265,'原始 (%)','right'),(.385,'干预后 (%)','right'),(.576,'配对差值（百分点）','center'),(.96,'差值和 95% 区间','right')]:
    text(x,.78,s,11,'#496579',align,True)
for i,(t,k,label) in enumerate(lines):
    a,b=val(ref,t,k),val(m,t,k)
    d,lo,hi=[float(diff[t,k][j])*100 for j in ['delta','lo','hi']]
    assert abs(d-(b-a))<1e-7 and -2<lo<=hi<6
    color='#136660' if d>0 else '#ad4827' if d<0 else '#516571'
    y=.746-(i+.5)*.068
    text(.04,y,label);text(.265,y,f'{a:.2f}',align='right');text(.385,y,f'{b:.2f}',align='right')
    ax.plot([lo,hi],[i,i],lw=2.25,color=color);ax.plot(d,i,'o',ms=6,color=color)
    text(.96,y,f'{d:+.2f}   [{lo:.2f}, {hi:.2f}]',11,color,'right')
text(.04,.097,'共 6 个主干，仅表中模型达到校准阈值。白细胞按 2,000 张底图配对，骨髓按 98 名患者配对。',10.5)
text(.04,.048,'落点由最高全图相似度确定。中心召回率使用原头开发阈值。区间反映评测样本波动，未重新拟合读出头。',10.5)
fig.savefig(out/'intervention.png',dpi=137,facecolor=fig.get_facecolor())
(out/'metrics.json').write_text(json.dumps({'overall':{'verified_intervention_pairs':len(lines)}}))
print('checked',len(lines),'paired contrasts')
