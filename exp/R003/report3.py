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
        assert len(a)==60 and not a.duplicated(['model','step','kind']).any()
        dev=a[a.kind=='dev']
        v=dev.pivot(index='model',columns='step',values='score').reindex(NEW)
        t.add('KU / WB 开发综合分','每列为更新步数。KU 和 WB 各两项，四项等权（%）。第 0 步共用同一初始权重。',v.rename_axis('模型').reset_index())
        for key,cols,labels,title,desc in [
            ('dev',['KU','Ra','WB3','S1'],['KU','Raabin → KU','WB','Raabin-Seg → WB'],'开发集四项分数',
             '两项分类均用 KU 五类 2344 张，报线性宏 F1。两项分割均用 WB 1026 张，报三类原型 mIoU。单位为 %。'),
            ('devred',['EC','ES'],['分类宏 F1','分割 mIoU'],'锁定后单列的 Elsafty 曲线',
             '分类 15172 窗，分割 2000 窗（%）。其中患者 17 与 C12 / S4 分别重合 5394 / 1000 窗。两项均不参与选步，不能作为独立测试证据。')]:
            x=a[(a.kind==key)&((a.step>0)|(a.model=='B0'))][['model','step']+cols].copy()
            x.loc[x.step==0,'model']='共同起点'
            x.columns=['模型','步']+labels
            t.add(title,desc,x)
        selection=pd.DataFrame({'峰值步':v.idxmax(axis=1),'峰值分':100*v.max(axis=1),
                                '4000 步':100*v[4000],'差值':100*(v.max(axis=1)-v[4000])})
        selection['加附表']=np.where(selection['差值']>2,'是','否')
        t.add('附表触发记录','开发峰值减去第 4000 步得分，严格大于 2 个百分点才加附表。主榜一律使用 4000 步。',selection.rename_axis('模型').reset_index(),False)
        extra=sorted(c.loc[c.model.str.endswith('-best'),'model'].unique())
        assert extra==sorted(m+'-best' for m in NEW if selection.loc[m,'差值']>2)
        for tab,modes,metric,title in [(c,['full','zero'],'macro','分类宏 F1'),(s[s.group=='all'],['full_linear','zero_linear','full_proto','zero_proto'],'fg','分割前景 Dice')]:
            ex=tab[tab.model.isin(extra)&tab['mode'].isin(modes)].copy()
            if ex.empty:continue
            assert not ex.task.isin(['C12','S4']).any()
            if 'head' not in ex:ex['head']=ex['mode'].str.split('_').str[-1]
            x=ex.pivot(index='task',columns=['model','head'],values=metric)
            x.columns=[f"{m[:-5]} {h}" for m,h in x.columns]
            t.add('提前峰值附表 · '+title,'均为 1000 步。域内全量与跨域零样本（%），IDB 对五折等权。C12、S4 仅评 4000 步。',x.rename_axis('任务').reset_index())
        for tab,modes,metric,title in [(c[c['head']=='linear'],['full','zero'],'macro','线性宏 F1'),(s[s.group=='all'],['full_linear','zero_linear'],'fg','线性前景 Dice')]:
            x=tab[tab.model.isin(EXTERNAL+NEW)&tab['mode'].isin(modes)].pivot(index='task',columns='model',values=metric).reindex(columns=EXTERNAL+NEW)
            assert x.notna().all().all()
            x.to_csv(dest/('main_'+metric+'.csv'))
            t.add('13 模型合表 · '+title,'单位为 %。前七列为现成模型，架构与预训练暴露不同。后六列为共同起点、同一预算、单训练种子。分母同表 1-1。',x.rename_axis('任务').reset_index())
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
    if night:
        t.add('图像与局部有效秩','对相同留出样本计算。两项 fraction 为有效秩除以最大可能秩。',a[a.model.isin(ms)][['model','dataset','cls_rank','cls_rank_fraction','patch_rank','patch_rank_fraction']],False)
        b=load('deciles')
        x=b[b.model.isin(ms)].pivot(index=['dataset','model'],columns='decile',values='error')
        t.add('按注意力十分位统计的分割错误','每图按末层 CLS 注意力从低到高分十组，表内为组内像素错率（%）。WB 384 张，KRD 179 张。',x.reset_index())
        b=load('classification_classes')
        x=b[b.model.isin(ms)&b.task.isin(['MDS','Cyto','KU'])&(b.tier=='Tail')&(b['head']=='linear')&(b['mode']=='full')]
        t.add('三库低频类别召回','按训练频数预先分层。count 为该类测试数，线性召回率单位为 %。',x.pivot(index=['task','label','count'],columns='model',values='recall').reset_index())
        x=s[s.model.isin(ms)&(s.task=='WB')&(s.group=='all')&s['mode'].isin(['full_linear','full_proto'])]
        t.add('WB 血小板与空泡召回','在 3098 张图上累积像素混淆矩阵，单位为 %。',x[['model','mode','recall3','recall5']].rename(columns={'recall3':'血小板','recall5':'空泡'}))
        x=s[s.model.isin(ms)&s.task.isin(['KRD','S3'])&s['mode'].isin(['full_linear','full_proto','zero_linear','zero_proto'])&(s.group!='all')]
        t.add('KRD 按偏心程度分组','偏心量大于 0.2 为 offcenter，其余为 central。报二类前景 Dice（%）。',x.pivot(index=['task','mode','group','n'],columns='model',values='fg').reset_index().astype({'n':int}))
        x=load('linear_proto')
        t.add('分类线性与原型差值','全量或零样本线性宏 F1 减原型宏 F1，单位为百分点。',pivot(x[x['mode'].isin(['full','zero'])],'linear_minus_proto',intra+cross))
    z=load('shift')
    z=z[z.model.isin(ms)&~z.aligned]
    for h in ['linear','proto']:
        for d in ['KU','Ace8','EC','WB','WB3','ES']:
            a=z[(z.task==d)&(z['head']==h)].pivot(index='view',columns='model',values='drop').reindex(columns=ms)
            a=a.rename(index={k+z:f'{k} α={alpha}' for k in ['D1','Ra','HR','MDS'] for z,alpha in [('1','1'),('5','0.5')]})
            desc='原图减扰动，分类为宏 F1、分割为前景 Dice，单位为百分点。α=1 完全替换，'+('' if night else 'α=0.5 半量混合，')+'self 为完整自重构，gray 为灰度。'
            q.add(f'{d} · {h} · 相对原图的变化',desc,a.rename_axis('视图').reset_index())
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
