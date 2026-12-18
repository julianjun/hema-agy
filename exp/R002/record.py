"""Compile the numbered factual record using the verified row sets."""
from facts import *
fig=Path('runs/R002/E4/20261218-110622-figures')
pair=Path('runs/R002/E4/20261218-110657-paired')
book=['---\nround: R002\nauthor: codex\n---\n# R002 结果（只记事实）']
def para(t):book.append(t)
def table(title,note,cols,rows):
    global seq
    seq+=1
    para(note)
    para(f'**表 {section}-{seq}　{title}**')
    lines=[cols,['---']+['---:']*(len(cols)-1),*rows]
    assert all(len(row)==len(cols) for row in lines)
    para('\n'.join('| '+' | '.join(map(str,r))+' |' for r in lines))
def start(k,title,summary,diff,expect):
    global section,seq
    section=k;seq=0
    para(f'## E{k} · {title}\n- **状态**：完成\n- **一句话摘要**：{summary}\n- **和方案不一样的地方**：{diff}\n- **对照跑前预期**：{expect}')
    para('### 核心结果')
def gallery(plots,notes):
    para('### 精选图表与实拍样例')
    para('\n'.join(f'- [{title}]({p}) — {caption}' for title,p,caption in plots))
    para('### 工程与复现细节')
    para('\n'.join('- '+t for t in notes))
def pct(v):return f'{100*v:.2f}'
def fmt(v):return f'{v:.3f}'
def bymodel(title,note,t,columns,ms=models):
    table(title,note,['模型']+columns,[[m,*map(pct,t.loc[m])] for m in ms])
def compare(ms):
    cols=['C','in4','C5','S','S5','Sproto','S0','tri']
    bymodel('终测对照','均为百分数。分类按任务等权平均宏 F1，分割按任务或方向等权平均 mIoU。少样本按 3 次固定抽样求均值，分类为配对标签空间，分割为 13 项。新模型均用第 4,000 步。',main[cols],
            ['分类12','域内4','分类5张线性','分割13','分割5图线性','分割5图原型','跨库28','三类12'],ms)
def trans(ms):
    bymodel('跨库及设备迁移','宏 F1（%）。跨库共 30 个方向，差为 1-NN 减线性头（百分点）。设备为 100X 四设备异机 12 方向，倍率为同设备 100X 到 40X 共 4 方向。',main[['cross_linear','cross_1nn','gap','device_linear','device_1nn','zoom_linear','zoom_1nn']],['跨库线性','跨库1-NN','差','设备线性','设备1-NN','倍率线性','倍率1-NN'],ms)
def traininfo(ms):
    t=[]
    for m in ms:
        v=gates[m];z=logs[m]
        t.append([m,f"{v['seconds']:.2f}",f"{v['p95']:.2f}",f"{1000*v['wait']:.2f}",pct(v['health']['f1']),f"{z.time.sum()/60:.1f}",f"{z.reserved.max():.2f}",fmt(z.loss.iloc[-1]),fmt(z['grad'].iloc[-1])])
    table('200 步验收与 4,000 步训练','每组 1 个预训练种子。每步 64 × 4 图，验收小探针为 WB 验证侧每类 24 张、共 120 张的 1-NN 宏 F1。训练分钟为各更新计时之和，显存为框架峰值预留，梯度范数取裁剪前。',['模型','验收中位秒','P95秒','平均等数据毫秒','验收 F1 %','训练分钟','预留 GiB','末步损失','末步梯度'],t)
def geom(ms):
    t=[]
    for m in ms:
        z=g[g.model==m].set_index('pool')
        t.append([m,f"{z.loc['six','rank']:.1f}",pct(z.loc['six','rank']/384),fmt(z.loc['six','cos']),fmt(z.loc['WB','cos']),*[fmt(z.loc['WB',k]) for k in ['nuc','cyto','bg','max_median','max_min']]])
    table('全局特征与局部相似度','六库 1,890 张的全局向量先减样本均值，以归一化奇异值的熵取指数得到有效秩。图块与全局向量的余弦按图平均。后三个区域余弦及两个图块范数比来自同一批 WB 测试图 512 张，按图先算再平均，排除自身配对。',['模型','六库秩','占384 %','六库图块-全局','WB图块-全局','核内','核-质','核-背景','最大/中位','最大/最小'],t)
def details(ms):
    return '、'.join(f'`{trained[m]}/`' for m in ms)+'。逐步记录见 steps.jsonl，四个保存点见 ema1000.pt 至 ema4000.pt。'
ms=['B0','M1']
start(1,'同一训练池上的基线与非对称重染','B0 与 M1 的 12 项分类分别为 69.84% 和 70.11%，跨库 28 方向分割分别为 70.58% 和 68.79%。',
      '用 R001 的 RGB 缓存和另行解码的原图统一缩放到 224×224，再做随机裁剪。染色越界参考用本轮训练池随机 4,000 张。与 R001 六库平衡参考的分母不同。WB 仅作体检或评估。首次建缓存漏读 BBBC 的修正目录，补入留出名单后重建。',
      '拟合率 100%，越界率 7.40%，分别达到高于 98%、低于 10% 的预期。核与胞质色相顺序翻转 11.28%，高于 5% 预期。B0 比初始模型分类高 11.59 点，跨库 28 方向低 4.09 点。M1 相对 B0 在 WB 强抖动多掉 1.54 点，AML 重染少掉 0.59 点。')
compare(['DINOv2','BloomS',*ms])
trans(ms)
bymodel('偏色与颜色读出','WB 共 3,099 张，强抖动和 AML 重染为扰动后减原图 mIoU（百分点）。来源为六库线性分类，类内为按细胞类型独立拟合后等权平均的胞质颜色宏 F1。两列嗜酸为色相旋转 90° 后减原图召回率（百分点）。',perturb[['clean','jitter','od','source','cond','ace','ku']],['WB原图','强抖动差','AML差','来源 F1','类内 F1','Ace嗜酸差','KU嗜酸差'],ms)
od=Path(cfg['od']);pool=Path(cfg['pool'])
lab=csv(od/'lab.csv');wbcheck=csv(od/'wb.csv')
def frac(v):return f'{int(v.sum())}/{v.count()}（{pct(v.mean())}%）'
table('染色体检','抽 2,000 张训练图，按参考样本 Lab 均值及标准差的马氏距离第 99 百分位判越界。WB 验证图按核和胞质的平均颜色比较明度、色相数值的先后顺序。仅检查 OD 插值与浓度缩放，不含后续灰度和抖动，不涉及色相圆周距离。',['检查项','所有有效样本','实际重染子集'],[
 ['原图越界',frac(lab.original>lab.threshold),frac((lab.original>lab.threshold)[lab.applied])],
 ['处理后越界',frac(lab.mixed>lab.threshold),frac((lab.mixed>lab.threshold)[lab.applied])],
 ['核质明度翻转',frac(wbcheck.L),frac(wbcheck.L[wbcheck.applied])],['核质色相翻转',frac(wbcheck.Hue),frac(wbcheck.Hue[wbcheck.applied])]])
parents=pd.read_parquet(pool/'train_pool_100k.parquet')
assert parents.parent.nunique()==len(parents)==100023
trace=np.load(pool/'trace.npy')
assert len(trace)==1024000 and trace.min()==0 and trace.max()==100022
donor=read(trained['M1']/'donors.json')
t=[[k,len(v),donor[k]] for k,v in parents.groupby('source',sort=False)]
table('统一训练池与 M1 供体','5 组共享训练池和抽样顺序，每组 1,024,000 次抽样。每张图有两个视图，M1 先排除自身来源再等概率选其他来源。供体次数为实际施加重染的视图数。',['来源代码','训练图','被用作供体的次数'],t+[['合计',len(parents),sum(donor.values())]])
traininfo(ms)
gallery([('跨源重染 24 对',od/'pairs.png','每两列为原图和重染，顶端为源与供体的池内行号。'),('损失与梯度','charts/training.pdf','横轴为更新步，纵轴为每 50 步均值。'),('开发集演化','charts/validation.pdf','左为三库分类，右为两库分割。'),('颜色读出','charts/color.pdf','横轴为偏色变化、来源或漂移，纵轴为颜色或形态读出。'),('同图强偏色对照',pair/'WB_extreme.png','按 R001 DinoBloom 预测变化率取最高 16 张，右侧为相同图上六个模型的前景 Dice。')],
 ['**跑法**：'+details(ms),f'**分组 / 逐样本**：`{pool}/` 的清单、trace.npy、D2_dev.npy、patients.json 和 `{od}/` 的 lab.csv、wb.csv、failures.csv。13 个来源在终版的全轮共用段，逐卡比对库名会有提示。额外读取的终测库清单只用于排除留出图。','**划分**：BMC 137,089 张候选中保留小类，排除 160681、38855。AML-Hehr 按 151/189 名患者选训练组，剔除 13415、18728。Raabin 训练排除 1148、2141、2127。D2 另取 21 张开发图。缺少患者编号的来源无法验证患者级独立。','**局限**：复用既有母图标识和已知近重复清单，未重新逐图鉴定跨库近重复。颜色方案同时改动多项增强。'])
start(2,'只把掩码视图上的监督扩展到全部图块','M2 对 B0 的分类差为 +0.50 点，跨库 28 方向分割差为 +1.08 点，5 图原型分割差为 +1.21 点。','首次试跑触发 12.5 GiB 分配保护。前 6 个骨干块在反向时重算中间量，保留微批 64、选中视图的 16,384 个图块联合归一化。混合精度的分块梯度与整块计算不逐位相同。','分类差约在 +0.5 至 +2.0 点预期下沿。跨库 28 方向和 5 图原型的增幅均小于 +1.5 点。可见位置交叉熵首末步均有下降。')
compare(['B0','M2'])
t=[]
for m in ['B0','M2']:
    for i in [1,1000,2000,3000,4000]:
        row=logs[m].iloc[i-1]
        t.append([m,i,fmt(row.masked),fmt(row.visible),fmt(row.patch)])
table('两种位置的交叉熵','每行取该步四个微批的均值。B0 的可见项为独立无梯度监测，训练项只对被遮挡位置按图加权。M2 的训练项覆盖选中的掩码视图中的全部位置。',['模型','步','被遮挡','可见','实际图块损失'],t)
table('分块数值核对','128 个合成向量、65,536 个原型，每块 32 个向量。列为相对不分块计算的最大绝对误差。首次混合精度输入梯度超过最初 1e-5 检查线，保留原误差，增加全精度校验。实际验收界限为 FP32 1e-5、BF16 5e-5。',['精度','教师概率','损失','输入梯度','权重梯度'],[[k,*[f'{v:.3g}' for v in arr]] for k,arr in zip(['FP32','BF16'],gates['M2']['chunk_errors'])])
traininfo(['M2'])
gallery([('可见与掩码损失','charts/tokens.pdf','两条曲线使用相同记录步。'),('M2 跨库低分样本',verified/'M2_lowdice.png','原图、真值、预测，前景 Dice 最低的 16 个方向与图像组合。'),('M2 分类错例',verified/'M2_errors.png','全量线性头误分类损失最高的 16 张，标明来源和真实、预测类别。')],
 ['**跑法**：'+details(['M2']),f'**分组 / 逐样本**：`{night}/M2/`，数值校验见 `{cfg["gates"]["M2"]}`。','**局限**：保留全模型 EMA，仅改图块监督范围，未引入文本分支。'])
start(3,'空间相似度约束与编码率目标','M3 和 M4 的跨库 28 方向分割分别为 71.92% 和 65.20%，四库三类分别为 71.05% 和 65.74%。','M3 首次验收遇到浮点类型冲突，改为两端均以 FP32 计算相似度矩阵误差。M4 在完整的 256 个投影向量上用 Cholesky 分解计算编码率与导数，反传时重算前 6 块。','M3 相对 B0 的 28 方向分割高 1.34 点，低于 +3 至 +7 点预期。M4 的六库有效秩为 175.3，B0 为 282.3。跨库 1-NN 减线性头分别为 −2.59 和 −2.53 点，B0 本轮未出现预期的正缺口。')
compare(['B0','M3','M4'])
trans(['B0','M3','M4'])
geom(['B0','M3','M4'])
t=[]
for i in [1,1000,2000,3000,4000]:
    u,v=[logs[m].iloc[i-1] for m in ['M3','M4']]
    t.append([i,f'{u.gram:.6f}',fmt(u.ratio),fmt((v.cls+v.patch)/2),fmt(v.rate),pct(v.rank_fraction),round(v.condition),fmt(v.ratio)])
table('训练中的空间约束与编码率','M3 梯度比在图块输出处计算，分子为加权空间损失，分母为 iBOT。M4 梯度比在全局投影处计算，分子为加权编码率，分母为对齐项。秩和条件数是训练投影头的批内量。',['步','M3 空间损失','M3 梯度比','M4 对齐','编码率','秩占256 %','条件数','M4 梯度比'],t)
para('M3、M4 验收期梯度比中位数分别为 '+fmt(np.median(gates['M3']['ratios']))+'、'+fmt(np.median(gates['M4']['ratios']))+'。固定权重分别为 2.0、0.0001953125。M4 首步两遍法与同一 Cholesky 分解整批自动微分的编码率、梯度最大绝对差均为 0，复算特征差为 0。另用 LU 分解核对，未乘权重的梯度最大差为 0.000415，超过 1e-5。验收只针对相同分解和精度下的两遍与整批差异。')
traininfo(['M3','M4'])
gallery([('空间损失与总损失','charts/training.pdf','左下为 M3 空间损失。'),('编码率训练轨迹','charts/rate.pdf','M4 的编码率、秩、条件数和梯度比。'),('核质与背景相似度','charts/geometry.pdf#page=2','每格按图等权，数值为余弦均值。'),('M3 跨库低分样本',verified/'M3_lowdice.png','原图、真值、预测。'),('M4 跨库低分样本',verified/'M4_lowdice.png','原图、真值、预测。')],
 ['**跑法**：'+details(['M3','M4']),f'**分组 / 逐样本**：`{night}/M3/` 与 M4 同结构目录。M3 于 04:15:53 结束，M4 同秒接续 3 号卡，05:45:38 结束。','**局限**：两者各自与 B0 比较。M4 同时移除原型层、温度、Sinkhorn 与 KoLeo，不单独归因。'])
start(4,'九模型统一评测','五组续训模型的全量分类为 69.60%–70.56%，全量分割为 88.25%–89.69%。28 方向跨库分割为 65.20%–71.92%，四库三类 12 方向为 64.23%–71.05%。','旧模型的既有任务使用 R001 成绩，补做属性和几何。新模型的近邻搜索使用 CPU，线性探针沿用原划分和参数搜索。图块与全局向量的余弦只在终点及旧模型上统计，没有中间步的几何曲线。','B0 的开发分类从 57.23% 到 73.75%，分割从 76.05% 到 74.61%。M2、M3 的终点图块与全局向量余弦分别为 0.073、0.132，B0 为 0.140。四个变体中无一超过初始 DINOv2 的 28 方向分割均值，M2、M3 超过其四库三类均值。')
para('前四行为外部参照。DINOv2 为初始 S/14，BloomS 为发布的 DinoBloom-S，RedDino 和 DINOv3 均为 S 版。B0 为本轮适配基线，M1 为非对称重染，M2 为全图块监督，M3 为空间相似度约束，M4 为编码率目标。各模型只做 1 次预训练或复用公开权重。所有百分数先按原精度汇总再四舍五入。')
bymodel('六轴主表与独立分母','与 R001 雷达图同口径。分类为 12 项宏 F1，分割为 13 项全量、28 个跨库方向及 13 项少样本 mIoU。0 表示不使用目标库训练标签，5 表示分类每类 5 张、分割每库 5 图。少样本为线性头，固定 17、37、57 三次支持集等权。最后两列另报域内 4 库全量分类和四库三类 12 方向分割。单位为 %。',main[['C','C0','C5','S','S0','S5','in4','tri']],['分类全量','分类0','分类5','分割全量','分割0','分割5','域内4','三类12'])
trans(models)
bymodel('5 张支持集的两种读出','分类为 12 项跨库配对的相同标签空间，分割为 13 项。三次固定支持集先在各任务内平均，再对任务等权。原型指按余弦相似度匹配类别中心。单位为 %。',main[['C5','Cproto','S5','Sproto']],['分类线性','分类原型','分割线性','分割原型'])
t=[]
for m in new:
    d=dev[dev.model==m]
    t.append([m,*[pct(v) for v in d.score],int(d.loc[d.score.idxmax(),'step']),f'{100*(d.score.max()-d.score.iloc[-1]):.3f}'])
table('开发集综合分与选步','分类线性宏 F1 三库均值和原型分割 mIoU 两库均值各占 50%。综合分为 %，末列为最优减第 4,000 步的百分点。没有模型超过附表门槛 2 点。',['模型','起点','1k','2k','3k','4k','最优步','差'],t)
table('开发集分项','起点共享。BMC、Ace 五类、KU 十三类使用训练侧拟合固定 C=1 的线性头与 1-NN。WB 用 1,028 张验证图，D2 从训练折固定留出 21 张，用其余 49 张拟合分割原型。单位为 %。',['模型','步','BMC','Ace','KU','线性均值','1-NN均值','WB','D2','分割均值'],
      [[r['model'] if r['step'] else '起点',r['step'],*[pct(r[k]) for k in ['BMC_linear','Ace_linear','KU_linear','linear','1nn','WB','D2','seg']]] for r in dev.to_dict('records') if r['step'] or r['model']=='B0'])
para('#### 分类和迁移分项')
para('AML 为 AML-Matek，MLL 为 MLL23，Ra 为 Raabin，HR 为 HRLS，Ace8 为 Acevedo 八类，Ace 为其五类，KU 为 KU-Optofil，Cyto 使用标注框裁剪，Bench 仅用干净图。H/L、C1/C2 保留设备代码。各表的 n 为该行目标测试图或框数，多个方向可重复使用同一测试图。')
def detail(title,note,d,index,metric='macro_f1',ms=models):
    z=pivot(d,index+['n'],metric)
    table(title,note,['任务','n',*ms],[[' → '.join(map(str,idx[:-1])),idx[-1],*[pct(r[m]) for m in ms]] for idx,r in z.iterrows()])
detail('12 项全量分类','各库原生标签，线性宏 F1（%）。',c[(c['mode']=='full')&(c['head']=='linear')],['dataset'])
detail('12 项配对零样本分类','源库训练、目标库测试。细胞迁移统一五类，两台配对设备用原生标签。线性宏 F1（%）。',c[c['mode']=='zero'],['source','dataset'])
for head,title in [('linear','线性头'),('proto','余弦原型')]:
    detail('分类每类 5 张 · '+title,'与配对零样本任务同标签，固定三组支持集。宏 F1（%）。',c[(c['mode']=='paired5')&(c['head']==head)],['dataset'])
def directed(title,note,d):
    tab=pivot(d,['source','target','n','probe'],'macro_f1')
    rows=[]
    for (src,dst,n),sub in tab.groupby(level=[0,1,2]):
        sub=sub.droplevel([0,1,2])
        rows.append([src+' → '+dst,n,*[pct(sub.loc['linear',m])+' / '+pct(sub.loc['1nn',m]) for m in models]])
    table(title,note+' 每格依次为线性头 / 余弦 1-NN 的宏 F1（%）。',['方向','n',*models],rows)
directed('六库有向分类迁移','六库共同五类，30 个异库方向，不含同库。',x[x.kind=='cross'])
directed('设备、倍率与显微镜迁移','100X 同设备 4 行为对角参照，异设备 12 行和 100X 到 40X 的 4 行单算。Ra2 只用淋巴和中性粒细胞。',x[x.kind.isin(['device','zoom','micro'])|((x.kind=='own')&~x.source.isin(six))])
para('#### 分割分项')
para('WB 为 WBCAtt+，RG 为 Raabin 分割，D1、D2 为 SSLSeg 两库，Nu 为 NuClick，KRD 为 KRD-WBC。tri 是背景、胞质、细胞核，bin 为二类，six 为 WB 六类。每项先合并该任务全部像素的混淆矩阵，再按类平均交并比，含背景。BM49、BBBC 仅有域内任务，跨库记为不适用。')
for mode,head,title in [('full','full','域内全量'),('support5','linear','每库 5 图线性头'),('support5','proto','每库 5 图原型')]:
    detail('分割 13 项 · '+title,'mIoU（%）。5 图行按三组支持集平均。',s[(s['mode']==mode)&(s['head']==head)],['target','task'],'miou')
for k,n in [('tri',12),('bin',16)]:
    detail(f'跨库分割 · {n} 个方向','行内源库到目标库，mIoU（%）。两张表合计 28 个方向。',s[(s['mode']=='zero')&(s.task==k)],['source','target'],'miou')
para('#### 颜色偏移、属性和表征')
for d,title,n in [('Ace','Ace 五类',3099),('KU','KU 十三类',5765),('WB','WB 三类分割',3099)]:
    t=shift_table(d)
    bymodel(title+' · 同图扰动',f'每种条件同一批 {n:,} 张，分类为宏 F1，分割为 mIoU，均为 %。三种模板取强度 1，全通道为 1.8，抖动为 2.0，反色为 Solarize。使用 R001 的三基底扰动缓存，与 M1 训练的二基底重染不同。',t,['原图','重构','D1','Raabin','AML','全通道','抖动','灰度','反色'])
table('强抖动与灰度的同图差值','强抖动减原图、原图减灰度，均为百分点。余弦漂移取 WB 图块均值向量，翻转为预测标签改变的像素比例。',['模型','Ace抖动差','KU抖动差','WB抖动差','Ace原-灰','KU原-灰','WB原-灰','漂移','翻转%'],[[m,*[pct(shift_table(d).loc[m,'jitter_2.0']-shift_table(d).loc[m,'clean']) for d in ['Ace','KU','WB']],*[pct(shift_table(d).loc[m,'clean']-shift_table(d).loc[m,'gray']) for d in ['Ace','KU','WB']],fmt(perturb.loc[m,'drift']),pct(shift_table('WB','flip').loc[m,'jitter_2.0'])] for m in models])
bymodel('专家标注的 5 项属性与类内胞质颜色','按 img_name 接回去重 WB 清单，训练 6,165 张、验证 1,028 张、测试 3,099 张。原色 224 输入，线性头固定 C=1。末列为各细胞类型独立拟合的宏 F1 等权均值。单位为 %。',attrtab,['染色质密度','胞质颜色','颗粒度','颗粒颜色','核形','类内胞质'])
counts=[]
for k in cond.columns:
    cmatrix=np.array(read(night/'B0/extra/attr'/f'cytoplasm_colour_{k}.json')['confusion'])
    counts.append([k,a[(a.model=='B0')&(a.group==k)&(a.task=='cytoplasm_colour')].classes.item(),*cmatrix.sum(1).tolist(),*[pct(cond.loc[m,k]) for m in models]])
table('同一细胞类别内的胞质颜色','前四列计数分别为训练侧颜色种数、测试侧蓝色、浅蓝色、紫蓝色图数。其后为类内宏 F1（%）。不计真值和预测均缺席的类别。嗜碱测试只有浅蓝，中性粒训练只有一种颜色，后者只输出训练常数。',['细胞','训练色数','蓝','浅蓝','紫蓝',*models],counts)
bymodel('嗜酸粒细胞色相敏感度与来源识别','前四列为嗜酸召回率，Ace 927 张、KU 140 张。用 R001 颜色探针，固定 C=1，色相增加 90°。后两列为 1,890 张均衡训练、22,220 张测试的六库来源宏 F1。单位为 %。',h[['Aceclean','Ace90','KUclean','KU90','clean','uniform']],['Ace原','Ace旋转','KU原','KU旋转','原图来源','统一重染来源'])
geom(models)
p=csv(pair/'WB_paired.csv')
table('同一批强偏色样本','按 R001 BloomS 从原图到强抖动的像素翻转率排序，分别取最高和中间各 16 张。每格为强抖动后的逐图前景 Dice 均值（%）。这是按旧模型排序的示例，主表仍用全部 3,099 张。',['选图','n',*models],[[label,len(sub),*[pct(sub[m+'_jitter_2.0'].mean()) for m in models]] for label,sub in [('中间',p.sort_values('BloomS_flip').iloc[1541:1557]),('最高',p.nlargest(16,'BloomS_flip')),('全部',p)]])
table('逐模型可回查材料','每个新模型对应 437 份核对清单内文件。错例取 12 项全量分类误分类损失最高的 16 张。低 Dice 取 28 个方向最低的 16 个图像与方向组合，并列沿用方向内原排序。样本图只在本机。',['模型','分类错例','低 Dice','主成分投影','分类校准及混淆矩阵'],[[m,f'[16 张]({verified}/{m}_errors.png)',f'[16 组]({verified}/{m}_lowdice.png)',f'[按类别和来源]({fig}/{m}_projection.pdf)',f'[12 页]({fig}/{m}_classes.pdf)'] for m in new])
gallery([('九模型六轴总表与三类分割','charts/radar.pdf','六轴中 0 和 5 分别为零样本和少样本，虚线对应外部模型。右图为四库三类 12 方向。'),('开发集随步数演化','charts/validation.pdf','共用初始点。两幅图的纵轴范围不同。'),('六库 30 方向','charts/directions.pdf','第 1 页为新模型，第 2 页为外部参照。圆点为线性头，三角为 1-NN。'),('偏色与颜色保留','charts/color.pdf','每个点代表一个模型。下降量按原图减扰动。'),('全局与局部表征','charts/geometry.pdf','首图为六库图像的奇异值、有效秩与余弦，第 2 页为 WB 的区域相似度。'),('中间样本对照',pair/'WB_typical.png','原图、强偏色、真值与逐图前景 Dice，使用旧模型翻转率居中的 16 张。')],
 [f'**跑法**：`{night}/`，执行代码对应 5e48f12，启动时 HEAD 为 6afb13c，运行目录 source 保存当晚脚本。12 月 18 日 02:32 到 06:26:50 共约 235 分钟，含主训与接续评测。旧模型补评另见 `{cfg["old"]}/`。',f'**分组 / 逐样本**：`{verified}/` 内各模型的 verified.csv 路径表、classes.csv 分类计数和 area.csv 面积分组。每个新模型核对清单共 1,932,767 行，含重复条件和方向，并非独立图数。原始明细在各模型 cpu、dense、shiftWB、shiftKU、shiftAce、hue 和 extra 目录。分割保留逐图指标与部分预测拼图，没有存全量像素掩膜。',f'**核查**：新模型每组 181 行分类、116 行迁移、119 行分割。由逐样本重建分类、迁移混淆矩阵和宏 F1，核对分割行数及各类 IoU 的平均值，未从全部像素重新算分。九模型同项分母一致，R001 旧模型六轴复算与 `{ref}/radar.csv` 一致。',f'**局限**：单次续训，三次少样本抽样不代表三个预训练种子。公开模型的训练暴露、输入尺寸与预算不同。WBCBench 仅限本人本机使用。早期失败记录保留在 lab，正式队列 status.json 未记录失败。'])
(out/'results.md').write_text('\n\n'.join(book)+'\n')
print('tables',sum(t.startswith('**表 ') for t in book))
