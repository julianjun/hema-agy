"""Create checked aggregate-only dashboard panels from completed T038 scores."""
from pathlib import Path
import argparse,csv,json,math
import numpy as np
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties

LABELS={'dino-s':'DINOv2-S','bloom-s':'DinoBloom-S','red-s':'RedDino-S','dino-b':'DINOv2-B','bloom-b':'DinoBloom-B','red-b':'RedDino-B','bloom-518':'DinoBloom-B 518','base':'原始起点'}
CORE=list(LABELS)[:6]
PANEL={
112:('换层或换读出后，分割与定位的差距有多大？','线性头与卷积头',
[('att.12.linear','mIoU','核质末层'),('att.6.linear','mIoU','核质第6层'),('att.12.conv','mIoU','核质卷积'),('krd.12.linear','mIoU','整细胞'),('bm.12.linear','centerAP','骨髓中心AP'),('bm.12.linear','AP50','骨髓框AP50'),('allocate.12.linear','recall','ALLocate召回'),('univali.12.linear','recall','UNIVALI召回')],
'前四列为平均交并比。骨髓首折 98 名患者。外部定位仅评已标可比目标。518 行单列，未和同尺寸通用模型比较。'),
113:('轻度偏色和去色各改变了多少预测？','分类宏 F1 与换机一致率',
[('att.rgb','f1','属性库原图'),('att.hsv+1','f1','轻正偏色'),('att.hsv-1','f1','轻负偏色'),('cyto.rgb','f1','23类原图'),('cyto.gray','f1','23类去色'),('camera','agree','换机一致率'),('Monocyte.cytoplasm_colour.rgb','f1','胞质色原图'),('Monocyte.cytoplasm_colour.gray','f1','胞质色灰度')],
'胞质色限单核细胞，原图和灰度各自训练、测试。换机一致率仅指几何核验通过的配对，不是准确率。'),
114:('两库互换后，五类识别和概率校准怎样变化？','宏 F1 和校准误差',
[('ace.within','f1','甲库内'),('ace-cyto.natural.source','f1','甲到乙'),('ace-cyto.natural.cbr','f1','甲到乙校正'),('ace-cyto.natural.source','ECE','甲到乙误差'),('cyto.within','f1','乙库内'),('cyto-ace.natural.source','f1','乙到甲'),('cyto-ace.natural.cbr','f1','乙到甲校正'),('cyto-ace.natural.source','ECE','乙到甲误差')],
'甲为 Acevedo，乙为 CytologIA。自然分布，线性探针。校正使用无标签目标批次。误差是 15 个等宽箱的 ECE，越低越好。'),
115:('聚合同一病例的细胞后，各模型的分类表现如何？','病例宏 F1 与宏 AUROC',
[('Haemorasis','f1','涂片 F1'),('Haemorasis','auc','涂片 AUROC'),('BM-cases','f1','骨髓 F1'),('BM-cases','auc','骨髓 AUROC')],
'涂片按原分区，测 69 袋。224 输入每袋至多 256 个，518 输入每袋至多 64 个。骨髓 441 人五折，合格细胞全取。两库分别解读。'),
116:('异常图块与全图特征的最高分落点是否同步？','落框、落掩膜与异常图块比例',
[('att','pib','裁图落框'),('att','inmask','裁图落掩膜'),('att.raw','relative_rate','裁图异常'),('bm','pib','骨髓落框'),('bm','inmask','骨髓落掩膜'),('bm.raw','relative_rate','骨髓异常')],
'异常按归一化前范数高于均值加三倍标准差计算。骨髓命中任一已标框。异常比例、相似度落点和任务分数分别报告。'),
117:('恢复局部匹配或关闭近邻正则，哪些任务发生变化？','同起点单细胞短训',
[('ace','f1','五类 F1'),('cyto','f1','23类 F1'),('att.12.linear','mIoU','核质'),('bm.12.linear','mIoU','骨髓前景'),('bm.12.linear','centerAP','骨髓中心AP'),('bm','pib','骨髓落框')],
'A 为短训基线，B 恢复局部匹配并固定全局权重，C 只关近邻正则。核质和前景为平均交并比。按相同步数比较，计算量有差别。'),
118:('同源输入形态和漏标处理的差值各有多大？','同源骨髓短训',
[('ace','f1','五类 F1'),('cyto','f1','23类 F1'),('att.12.linear','mIoU','核质'),('krd.12.linear','mIoU','整细胞'),('bm.12.linear','mIoU','骨髓前景'),('bm.12.linear','centerAP','骨髓中心AP'),('bm.12.linear','AP50','骨髓框AP50'),('bm','pib','骨髓落框')],
'F0 单细胞，F1 视野块，F2 加随机缺标监督，F3 按亮度和饱和度屏蔽未标非空白。无全标监督对照。核质、整细胞和骨髓前景为平均交并比。')}
def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def parse(d,no):
    rows=read(d/'scores.csv');ps=read(d/'paired.csv')
    keys=lambda z:(z['model'],z['task'],z['metric'])
    ix={keys(z):float(z['value']) for z in rows}
    assert len(ix)==len(rows)
    for z in ps:
        k=keys(z);ref=(z['ref'],*k[1:])
        assert abs(ix[k]-ix[ref]-float(z['delta']))<1e-8
        assert float(z['lo'])<=float(z['hi'])
    assert all(math.isfinite(x) for x in ix.values())
    models=CORE+(['bloom-518'] if no in (112,114,115) else [])
    if no==117:models=['base','A-400','B-400','C-400','A-800','B-800','C-800']
    if no==118:models=['base','F0','F1','F2','F3']
    if no>=117:
        for arm in (['A','B','C'] if no==117 else ['F0','F1','F2','F3']):
            hist=read(d/(arm+'-updates.csv'))
            assert list(map(lambda p:int(p['step']),hist))==list(range(801))
            assert all(abs(float(a['lr'])-7.071067811865475e-5)<1e-12 for a in hist[100:])
            assert all(float(a['local'])==0 for a in hist[1:]) if arm!='B' else all(float(a['local'])>0 for a in hist[1:])
    title,label,items,caption=PANEL[no]
    table=[]
    for m in models:
        vs=[100*ix[m,t,k] for t,k,_ in items]
        assert all(0<=v<=100.0001 for v in vs)
        table.append([LABELS.get(m,m)]+[round(val,3 if no==116 else 2) for val in vs])
    panel=dict(priority='main' if no in (112,114,117,118) else 'normal',title=title,label=label,columns=[a[2] for a in items],unit='%',rows=table,caption=caption)
    return panel,items,ps

def plot(out,no,panel,columns,ps):
    pairs=[]
    if no<117:
        pairs=[('bloom-s','dino-s','小型  ·  DinoBloom − DINOv2'),('bloom-b','dino-b','基础型  ·  DinoBloom − DINOv2')]
    if no==117:pairs=[('A-800','base','基线 − 起点'),('B-800','A-800','开局部 − 基线'),('C-800','A-800','关正则 − 基线')]
    if no==118:pairs=[('F1','F0','视野块 − 单细胞'),('F2','F1','增加缺标监督'),('F3','F2','增加屏蔽'),('F3','F1','屏蔽监督 − 纯自监督')]
    if no==112:
        columns=[('att.6.linear','mIoU','核质 · 第6层线性'),('att.12.linear','mIoU','核质 · 末层线性'),('att.12.mlp','mIoU','核质 · 末层逐块网络'),('att.12.conv','mIoU','核质 · 末层卷积'),('raabin.12.linear','mIoU','核质 · Raabin'),('krd.12.linear','mIoU','整细胞 · KRD'),('bm.12.linear','centerAP','骨髓 · 中心 AP'),('bm.12.linear','AP50','骨髓 · 框 AP50'),*columns[-2:]]
    if no==113:columns=columns[:3]+[('cyto.hsv+1','lost','23类正偏色 · 对变错'),('cyto.hsv+1','recovered','23类正偏色 · 错变对')]+columns[3:]
    if no==114:columns=[a for a in columns if a[1]=='f1']+[('ace-cyto.heavy.cbr','f1','甲到乙偏态校正'),('cyto-ace.heavy.cbr','f1','乙到甲偏态校正')]
    if no==116:columns=[a for a in columns if a[1]!='relative_rate']
    lookup={(z['model'],z['ref'],z['task'],z['metric']):[100*float(z[q]) for q in ('delta','lo','hi')] for z in ps}
    columns=[(t,k,v) for t,k,v in columns if all((m,b,t,k) in lookup for m,b,_ in pairs)]
    assert len(columns)>=3
    plt.rcParams['font.family']=['Noto Sans CJK JP','DejaVu Sans']
    width=max(11,4.1*len(pairs)+2.8)
    fig,axes=plt.subplots(1,len(pairs),figsize=(width,2.65+.5*len(columns)),squeeze=False)
    fig.patch.set_facecolor('#fafaf8')
    for j,(a,b,lab) in enumerate(pairs):
        ax=axes[0,j];ax.set_facecolor('#fafaf8')
        arr=np.array([lookup[a,b,t,k] for t,k,n in columns])
        lim=max(1,np.abs(arr).max()*1.18)
        ax.set_xlim(-lim,lim*1.65);ax.set_ylim(len(arr)-.5,-.5)
        ax.axvline(0,color='#57717e',lw=1)
        for i,(v,l,h) in enumerate(arr):
            col='#08655f' if v>=0 else '#b34a23'
            ax.plot([l,h],[i,i],color=col,lw=2)
            ax.plot(v,i,'o',color=col,ms=6)
            ax.text(1.52*lim,i,f'{v:+.2f}',ha='right',va='center',fontsize=10,color=col)
        ax.set_yticks(range(len(arr)),[c[2] for c in columns] if j==0 else [])
        ax.set_xticks([-lim*.75,0,lim*.75],[f'{-lim*.75:.1f}','0',f'{lim*.75:.1f}'])
        ax.set_title(lab,color='#203646',fontsize=12,pad=15)
        ax.grid(axis='y',color='#dedfda',lw=.6);ax.tick_params(length=0,pad=7,labelcolor='#254051')
        for spine in ax.spines.values():spine.set_visible(False)
    fig.suptitle(panel['title'],x=.02,y=.97,ha='left',fontsize=17,color='#132d40',weight='bold')
    fig.text(.022,.047,'点为配对差值，横线为 95% 重采样区间。各列横轴独立，单位为百分点。单种子，区间只反映评测样本差异。',color='#475e6a',fontsize=10)
    fig.tight_layout(rect=(.015,.09,.992,.95),w_pad=1)
    fig.savefig(out,dpi=145,facecolor=fig.get_facecolor());plt.close(fig)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('directory',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args();d=args.directory;no=int(d.name.split('-')[1])
    panel,items,ps=parse(d,no)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'display.json').write_text(json.dumps(panel,ensure_ascii=False,indent=2))
    plot(args.out/'paired.png',no,panel,items,ps)
    print(panel['columns'])
    for item in panel['rows']:print(item)

