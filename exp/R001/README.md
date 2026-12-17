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
