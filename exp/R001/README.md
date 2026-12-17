# R001 运行说明

所有入口均通过 `./bin/lab run R001 E编号 --data 真实库名列表 --name 短名 --detach -- env PYTHONPATH=/tmp/r001pkg OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 /memory/julian_jun/conda_envs/DL/bin/python -Bu exp/R001/脚本.py` 运行。每次的参数和工作目录见对应的 `meta.json`。仅在本地保留图像、权重、样本清单和预测。辅助依赖为 timm 1.0.32 和 openpyxl。模型权重及官方 DinoBloom 实现从本机 hema-foundation 目录读取。DINOv3-S 在 E4 的 hf 步骤下载，使用前核对 SHA-256。DINOv2 的键名转换沿用 hema-foundation 的 hema_pretrain/models.py。

- E1 的 unpack 用 bsdtar 解开 Raabin 的 Train、TestA、GroundTruths_bmpformat 三个原包。verify.py 核对标签及跨划分近重复。
- E3 的 audit.py 查视野号、COCO 类别和图名，抽查 MLL23 近重复。E4 的 layout.py、encoder.py 查原包格式和模型前向。
- E2 的 `data.py --smoke`、`data.py`、`smoke.py --smoke`、`stains.py`、`measure.py --smoke`、`measure.py` 依次对应 parents、rgb、smoke、snmf、pilot、paired。单轮使用已有唯一的 unpack、rgb、snmf 目录。pilot 只用训练和验证样本，不能计入正式分数。运行前先查看本轮审批与回答。

## E2 计算口径

- Ace 和 WB 按母图文件名对齐，接受 WB 官方分区，隔离训练侧 4 张、验证侧 2 张。KU 按患者表。RG 掩膜的 100 是核、255 是胞质，D1 是 255 核、128 胞质，WB 是 2 核、1 和 5 合为胞质。其余像素作背景。中性粒包括普通分叶和杆状核。分层拆分使用随机种子 20261217。
- 分类使用 224 输入。分割统一缓存为 512，patch14 的图像再缩到 448，掩膜最近邻。五个模型均冻结，按 ImageNet 均值和标准差归一化，混合精度前向。分类用最终 CLS，分割用归一化 patch。标签、原始文件索引见 rgb 下各库 JSON。
- 每张图在光密度空间用 3 个单位基向量做非负分解。W 在约 2048 个均匀取样像素上用 32 轮乘法更新，列顺序以蓝、粉、紫三个预设方向作最大总余弦匹配。方向仅为排序参考，未经化学光谱标定。固定 W 后逐像素枚举非负支持集求 H，L1 系数 0.001，缓存为半精度。远端模板只对训练图的单位基取均值并重新归一化。E2 仅用 Raabin Train 估计远端模板，不使用 TestA/B。D1 只用 210 张训练图，AML 只用五类训练图。
- 56 种条件包括原图和无扰动重构、3 个远端模板各 5 档、全通道及逐通道各 8 档、5 档 ColorJitter 和 2 个单项对照。ColorJitter 的顺序和方向由固定样本序号决定。每图固定等权抽取 64 个像素，CIELAB 空间最优一一匹配的均方根距离作为经验 W2。相同原图和扰动只计算一次，跨模型共用。
- 分类探针按验证 macro-F1 从 0.001、0.01、0.1、1、10 选 C。分割探针为 BN 加 1×1 卷积，AdamW 的学习率 0.0001、0.0003、0.001 与权重衰减 0.0001、0.001 全组合，批量 32，各训 10 轮，按最后一轮验证 mIoU 选参。RG 在训练池按母图预留约 12% 验证，选参后在 739 张上重训。无测试集选参。分割 mIoU 和 Dice 用全测试集像素混淆矩阵，三类宏平均含背景。逐样本 Dice 列为两前景类平均，双空类记缺失。分割翻盘率按像素算，漂移用 patch 特征空间均值。所有翻盘和漂移均相对原图。
- `best.png` 和 `worst.png` 按各扰动相对原图最大的样本损失增量排序。首列原图，分割首列下方是真值，其余下方为预测。末列是该样本最大增量条件。分类栏使用真值编号和预测编号，顺序见分组表。全部医学图像限本机。

## E1、E3、E4

12 月 17 日研究员在对话中选择 A，保留留出侧，隔离训练侧。原话和代录来源在本轮 answers.json。恢复运行时使用 lab run 的 --note。原包和已有数据未修改。

| 入口 | 输出短名 | 产物 |
|---|---|---|
| E1 sources.py shared | shared | MLL、AML、HR、Ra、D2 母图与 RGB |
| E3 sources.py 100、E1 sources.py 40 | crop100、crop40 | 四种设备两档倍率的框及标签。COCO 有符号宽高按两个端点取最小与最大值 |
| E1 domain.py templates、domain.py cache | templates、transfer | 域颜色统计、原图和双向变换后的分类特征 |
| E1 matrix.py | matrix | 各源库、各模型的分类迁移结果 |
| E3 aug.py、finger.py、diagnose.py、verify3.py | envelope、probes、diagnostics、verify | 训练折颜色边界、验证折明暗和色相、分类器、UMAP 与核对 |
| E4 full.py parquet、full.py others Nu BBBC KRD BM49 Cyto、near.py | parquet、others、near | 其余分类、分割缓存与跨划分候选。首次 BBBC 原图和掩膜的后缀不同时读取失败，单独以 full.py others BBBC 补跑至 fix |
| E4 classify.py cache、classify.py score | embeddings、classification | 训练侧隔离清单、冻结分类特征、线性头与最近邻及少样本评估 |
| E1、E4 dense.py | dense | 三类、合并前景、分组件和独立语义组分割。E1 的 mini 只是共用代码在 D1 训练折的输入检查 |
| E1、E4 checkcls.py、summary.py | verifycls、summary | 逐项核对、分类诊断与总表 |

E1、E4 分类使用归一化的 CLS 或 GAP。线性分类在源域选 C（0.1、1、10），有官方验证折时使用官方折，无验证折时从训练侧按母图预留 12%，选好 C 再用原训练侧拟合。Acevedo 额外三类各预留约 12% 训练母图。最近邻按归一化向量的点积查找。E1 的原图分和两个方向的重染分都相对于同一源模型的域内分计算掉点，按无向库对取双向掉点均值后计算 Spearman 相关。

E1 颜色距离在训练折计算。每图固定抽取 48 个像素形成候选池，按库固定抽取 1,024 个等权点做 Lab 最优匹配，去纯白是排除三个通道均为 255 的点。光密度模板取 3 簇中最大簇中心并归一化，浓度取训练图各自第 99 百分位的中位数。Reinhard 用单图均值和标准差对齐对端训练折。LeukemiaAttri 保留 none 原标签，100X 互测，40X 仅作同比设备的目标。Raabin TestB 没有独立训练折，专项只测两类原图。

E3 颜色范围用六库平衡训练集上的样本协方差与马氏距离第 99 百分位。没有单独验证折时，从平衡抽样外的训练图抽取验证样本。每个单项增强均实际应用，不乘源码中触发概率。色相是区域平均 RGB 在 HSV 中的角度，按数值顺序比较，跨过 0 度会改变顺序，无色时留空。探针固定 C=1。六库统一染色参考 Acevedo，设备参考 H_100X_C1。独立的颜色消融中物理视图仅用 Raabin 训练基底替换，保留浓度。

E4 同类别配对的主指标为宏平均 F1 或 mIoU。BMC 与 MDS-BM 用共同五类（含杆状与分叶中性粒），LeukemiaAttri 用原类别，Raabin 迁移到外周血库时按五类。支持集种子 17、37、57。类别原型使用归一化特征均值和余弦匹配，线性头 C=1。分割以 5 张完整非空掩膜合计覆盖全部前景类，按 512 掩膜统一支持集，原型按 patch 的区域覆盖率加权，线性头固定学习率 0.001、权重衰减 0.0001、30 轮。未用额外目标验证集选少样本参数。WB 组件组另计背景和五组件。ResNet-50 将 C5 上采样至 C4 后拼接，Red224 仅是 RedDino 的分辨率对照。分割全量头沿用 E2 六组参数和 10 轮。原型分数为相似度，softmax 值不作校准概率解释。

### 并行与复核

- 本轮 E4 的 `151439-dense` 沿用启动时每个进程一个 CPU 计算线程。四个 GPU 进程按模型分工，ResNet-50 的 3072 通道特征超过单卡容量，按批从内存取数。模型训练完成前，分割头只在进程里。运行中没有重启或替换这批任务。
- 后续启动 dense.py 时，默认每个 GPU 进程用 4 个 CPU 计算线程，可用 LAB_DENSE_THREADS 控制。主机特征按批用 index_select 取行。特征和掩膜放得下且能留出 8 GiB 时整块送显卡。未用此修改重跑本轮模型。
- E4 最后由 `finish4.py` 在一次 lab run 内并行执行分类逐样本核对、分割核对、汇总与校准图，最多 20 个 CPU 进程。分类图按模型分为 6 份后由 pdfunite 合并。E1 的分类核对、汇总与数字摘录仍分别使用 checkcls.py、summary.py、report1.py。
