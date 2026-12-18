"""Produce numbered tables from immutable summaries. Only the assigned round is touched."""
from collect3 import *
import shutil
from collections import Counter
ROUND=Path('research/rounds/R003')
def markdown(df,percent=True,digits=2):
    def show(v):
        if pd.isna(v):return '—'
        if isinstance(v,(float,np.floating)):return f'{v*(100 if percent else 1):.{digits}f}'
        return str(v)
    lines=['| '+' | '.join(str(x) for x in df.columns)+' |','|---|'+'---:|'*(len(df.columns)-1)]
    for row in df.itertuples(index=False,name=None):
        lines.append('| '+' | '.join(map(show,row))+' |')
    return '\n'.join(lines)
class Tables:
    def __init__(self,exp,start):
        self.exp=exp;self.i=start;self.lines=[]
    def add(self,title,desc,df,percent=True):
        self.lines.append(f'**表 {self.exp}-{self.i}　{title}**\n\n{desc}\n\n'+markdown(df,percent))
        self.i+=1
    def text(self):return '\n\n'.join(self.lines)
def tables(dest,night):
    ms=(NEW if night else EXTERNAL)
    def load(name):return pd.read_csv(dest/(name+'.csv'))
    c=load('classification');s=load('segmentation_means')
    t=Tables(4 if night else 1,2)
    q=t if night else Tables(2,2)
    def pivot(df,key,tasks):
        v=df.pivot(index='task',columns='model',values=key).reindex(index=tasks,columns=ms)
        return v.rename_axis('任务').reset_index()
    if night:
        a=load('development')
        for key,title in [('dev','KU / WB 开发演化'),('devred','锁定后单列的 Elsafty 演化')]:
            v=a[a.kind==key].pivot(index='model',columns='step',values='score').reindex(NEW)
            t.add(title,'各步开发分（%）。KU / WB 四项等权。Elsafty 分类和分割各一半，不参与选步。',v.rename_axis('模型').reset_index())
        panel0=load('classification_summary')
        extras=panel0[panel0.model.str.endswith('-best')]
        if len(extras):
            ex=extras[(extras['head']=='linear')&extras['mode'].isin(['zero','full'])]
            t.add('提前峰值附表','仅开发分较第 4000 步高出 2 点以上的早期模型，分类宏 F1（%）。',ex[['model','task','macro','ba']])
    intra=['KU','Ace8','HR','Cyto','MDS','EC','IDB']
    cross=list(CROSS)
    for names,mode,label in [(intra,'full','域内全量'),(cross,'zero','跨域零样本')]:
        a=c[c['mode']==mode]
        for h,metric,name in [('linear','macro','线性宏 F1'),('linear','ba','线性平衡准确率'),('proto','macro','余弦原型宏 F1')]:
            t.add(label+'分类 · '+name,'百分数。IDB1 对五折等权平均。真值框任务只测已知位置的分类。',pivot(a[a['head']==h],metric,names))
        for tier in ['Head','Medium','Tail']:
            t.add(label+'分类 · '+tier,'按源训练频数分组，表中是组内各类召回率的平均值（%）。',pivot(a[a['head']=='linear'],tier,names))
    crossfew=[k for k in cross if k not in ('C10','C11')]
    for h in ['linear','proto']:
        for n in [5,20]:
            for mode,subset in [('target',intra+crossfew),('adapt',crossfew)]:
                a=c[(c['mode']==mode+str(n))&(c['head']==h)]
                t.add(f'分类 {n} 张 / 类 · {h} · '+('仅用目标支持集' if mode=='target' else '加入源域先验'),'宏 F1（%），3 组嵌套支持集均值，MDS 小类上限取实际张数。',pivot(a,'macro',subset))
    a=load('matched_drop')
    t.add('跨域分类掉分','同目标、同白名单的域内线性宏 F1 减去零样本线性宏 F1，单位为百分点。',pivot(a[a['head']=='linear'],'drop',crossfew))
    for k,tasks in [(6,['WB']),(3,['WB3','S1','S2']),(2,['KRD','ES','BBBC','BM49','S3','S4'])]:
        p=s[(s.k==k)&(s.group=='all')]
        for h in ['linear','proto']:
            a=p[p['mode'].isin(['full_'+h,'zero_'+h])]
            keys=['fg','miou']+[f'dice{i}' for i in range(1,k)]
            if k==3:keys+=['whole']
            labels=['前景 Dice','全类 mIoU']+({2:['目标'],3:['胞质','核','整细胞'],6:['胞质','核','血小板','红细胞','空泡']}[k])
            df=a[a.model.isin(ms)][['task','model']+keys].copy()
            df.columns=['任务','模型']+labels
            t.add(f'{k} 类分割 · {h}','百分数，先在全测试母图累加混淆矩阵，S 编号为零样本。',df.sort_values(['任务','模型']))
        for n in [5,20]:
            df=p[p.model.isin(ms)&p['mode'].str.startswith(('target'+str(n),'adapt'+str(n)))]
            v=df.pivot(index=['task','model'],columns='mode',values='fg')
            t.add(f'{k} 类分割 · {n} 张支持母图','前景 Dice（%），3 组支持集均值。target 只用目标域，adapt 加入源域先验。',v.reset_index())
    a=s[s.task.isin(['S1','S2'])&s['mode'].isin(['zero_linear','zero_proto'])&s.model.isin(ms)]
    t.add('跨库核质分层','共同四类 2749 张，嗜碱 349 张，全量 3098 张。单位为百分数。',a[['task','model','mode','group','n','fg','miou','dice1','dice2','whole']].assign(n=a.n.astype(int)))
    a=load('geometry')
    t.add('留出侧表征探针','外观与坐标为 R²，空间匹配、区域 IoU、空间熵、有效秩比例为 0–1，距离单位为 patch。',a[a.model.isin(ms)][['model','dataset','rgb','hist','hog','dct','lbp','coordinate','spatial_entropy','match','region_iou','patch_rank_fraction','distance']],False)
    z=load('shift')
    z=z[z.model.isin(ms)&~z.aligned]
    for h in ['linear','proto']:
        for d in ['KU','Ace8','EC','WB','WB3','ES']:
            a=z[(z.task==d)&(z['head']==h)].pivot(index='view',columns='model',values='drop').reindex(columns=ms)
            a=a.rename(index={k+z:f'{k} α={alpha}' for k in ['D1','Ra','HR','MDS'] for z,alpha in [('1','1'),('5','0.5')]})
            q.add(f'{d} · {h} · 相对原图的变化','原图减扰动，分类为宏 F1、分割为前景 Dice，单位为百分点。α=1 完全替换，α=0.5 半量混合，self 为完整自重构。',a.rename_axis('视图').reset_index())
    aa=load('attributes')
    aa=aa[aa.model.isin(ms)]
    for key in ['cytoplasm_colour','granule_colour','nucleus_shape','chromatin_density']:
        a=aa[aa.attribute==key].pivot(index='cell',columns='model',values='accuracy').reindex(columns=ms)
        a['多数类']=aa[aa.attribute==key].groupby('cell').baseline.first()
        q.add('类内解码 · '+key,'准确率（%），训练标签无变化者记为 —，不计入汇总。',a.rename_axis('类别').reset_index())
    if not night:
        q.add('属性支持数','同一标签的样本计数，按训练侧和测试侧分别列出。',aa[aa.model==ms[0]][['cell','attribute','train_counts','test_counts']])
        a=load('source')
        q.add('同类猜来源','每类在六个来源间均衡，准确率（%）。',a.pivot(index='cell',columns='model',values='accuracy').reindex(columns=ms).reset_index())
    u=load('shift')
    a=u[u.model.isin(ms)&u.aligned&(u['head']=='linear')].pivot_table(index='task',columns='model',values='drop').reindex(columns=ms)
    q.add('无标签统计量对齐后剩余掉分','四供体全量替换等权均值，分类线性宏 F1 百分点。使用了测试特征的均值和方差，仅作诊断。',a.reset_index())
    (dest/('E4.md' if night else 'E1.md')).write_text(t.text())
    if not night:(dest/'E2.md').write_text(q.text())
