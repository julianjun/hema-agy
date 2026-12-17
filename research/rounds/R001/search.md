---
round: R001
author: codex
via: recovered verbatim from .lab/calls/20261217-024355-codex-search-R001/last.md
at: 2026-12-17 03:23
---
# R001 检索

## 一句话总结

同行已有“跨数据集迁移、染色处理对照、少量目标域标注适配”的实验，但现有证据不支持预先断言“ColorJitter 和灰度化都不适合血细胞”：最可借的是**分别消融增强组件**和**在同一图像的不同染色版本上检查预测与特征稳定性**。

本次检索支撑三个决定：厘清预训练与评估数据是否重合、核对候选标签来源、明确颜色诊断和下游评估的口径。检索截至 2026-12-17；先运行了 `lab lit local`，未找到既往检索记录，随后使用联网原文、官方代码、`lab papers` 和 `lab lit`。本地数量与查重信息引用现有数据集笔记，本次未重新统计。下文所有论文性能数字均为**作者报告，仅供参考，未本地验证**。

## 分诊表

| 论文 | 会议年份 | 档次 | 和我们的关系 | 建议 Gemini 怎么读 | 我读到 |
|---|---|---|---|---|---|
| [DinoBloom](https://arxiv.org/abs/2404.05022) | MICCAI 2024 | 主会，有代码 | 主要前作；预训练范围与增强配方 | 精读：第 2–3 节、图 1、表 1–3，并对照训练代码 | 全文、官方代码 |
| [Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11) | MICCAI 2021 | 主会 | 直接包含骨髓实例分割与染色矩阵混合 | 精读：第 2–3 节、表 1–2 | 全文 |
| [Stain-aware Domain Alignment，SADA](https://arxiv.org/abs/2412.02976) | arXiv 2024；检索到 Information Fusion 2026 记录 | 本次读预印本版本，有代码地址 | 血细胞染色迁移、局部对齐、跨域分类 | 精读：第 III–IV 节、表 I–III | 预印本全文 |
| [DINOv3](https://arxiv.org/abs/2508.10104) | arXiv 2025 | 大组，有官方代码 | 冻结特征分类、密集线性探针与零样本定义 | 精读：第 6.1、7.3 节，附录 D.1、D.7 | 全文及附录 |
| [RedDino](https://arxiv.org/abs/2508.08180) | MICCAI 2025 | 主会，有代码 | 血细胞领域增强改动与跨来源分类 | 精读：第 2、3.1–3.3 节，图 2、表 1–2 | arXiv v2 全文、官方 README |
| [Benchmarking Self-Supervised Learning on Diverse Pathology Datasets](https://openaccess.thecvf.com/content/CVPR2023/html/Kang_Benchmarking_Self-Supervised_Learning_on_Diverse_Pathology_Datasets_CVPR_2023_paper.html) | CVPR 2023 | 主会，有模型与配置 | 直接消融强弱 ColorJitter、灰度化、染色增强 | 精读：第 3.2、5.6 节、图 3、表 7 | 全文 |
| [RandStainNA](https://arxiv.org/abs/2206.12694) | MICCAI 2022 | 主会，有代码 | 用真实染色统计限制增强范围 | 精读：第 2–3 节、图 4、表 1–2 | 全文 |
| [Quantifying the effects of data augmentation and stain color normalization…](https://arxiv.org/abs/1902.06543) | Medical Image Analysis 2019 | 系统实验，有多次重复 | 颜色增强与归一化不能混为一个处理 | 精读：第 3–6 节 | 全文 |
| [Stain-invariant self supervised learning for histopathology image analysis](https://arxiv.org/abs/2211.07590) | arXiv，所读版本 2023 | 预印本 | 同图多染色版本的特征与预测稳定性 | 精读：第 III 节、表 I–II、补充材料 | 全文及补充材料 |
| [Can You Trust Frozen Hematology Foundation Models under Acquisition Shift?](https://arxiv.org/abs/2608.25148) | HemaRAI 2026，MICCAI 附属 workshop；作者注明 oral | Workshop，不能当 MICCAI 主会 | 已做冻结血细胞模型跨域迁移与预训练暴露审计 | 精读：第 3–5 节、附录 A.9、A.12、A.14 | 全文及附录 |
| [Improving the generalizability of white blood cell classification with few-shot domain adaptation](https://pmc.ncbi.nlm.nih.gov/articles/PMC11648780/) | Journal of Pathology Informatics 2024 | 期刊，有代码 | 血细胞颜色处理、目标域少样本适配及消融 | 精读：Material and methods、Ablation study、附录 C–D | 全文、官方 README |
| [WBCAtt+: Fine-Grained Pixel-Level Morphological Annotations for White Blood Cell Images](https://arxiv.org/abs/2605.19692) | Medical Image Analysis 2026，按作者仓库署名 | 数据集论文，有代码 | 像素真值来源与人工修订流程 | 精读：第 3.1–3.2 节、附录 A.2–A.3 | 预印本全文、官方仓库 |
| [Raabin-WBC 原始发布论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC8782871/) | Scientific Reports 2022 | 数据集原文 | 双专家分类、TestA/TestB、核与胞质标注 | 精读：Ground truths、Classification results、表 7 | 全文 |
| [MLL23 原始发布论文](https://doi.org/10.1038/s41597-025-06223-x) | Scientific Data 2025 | 数据集原文 | 专家标签、去重、DinoBloom 的 LA 来源 | 精读：Methods、Technical Validation、首段及参考文献 16 | 全文 |
| [HRLS 原始发布论文](https://doi.org/10.1038/s41597-023-02378-7) | Scientific Data 2023 | 数据集原文 | 专家监督下人工分类标注 | 精读：Ground truth labeling、Technical Validation | 全文 |
| [MDS-BM 原始发布论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12635297/) | Scientific Data 2025 | 数据集原文 | 专家复核分类；摘要与正文类数不一致 | 精读：Data annotations、Technical Validation | 全文 |
| [KU-Optofil PBC 原始发布论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC13005019/) | Scientific Data 2026 | 数据集原文 | 专家技师标注、图像级及患者级划分 | 精读：Expert Annotation、Train/Validation/Test Splits | 全文 |
| [LeukemiaAttri](https://papers.miccai.org/miccai-2024/020-Paper4180.html) | MICCAI 2024 | 主会 oral，有代码 | 跨倍率、跨设备对应细胞及专家属性标签 | 精读：第 2 节及补充材料的数据构建部分 | 全文、官方 README |
| [SCKansformer](https://arxiv.org/abs/2406.09931) | arXiv 2024；仓库标注 JBHI | 本次读预印本版本 | BMCD-FGCD 分类标签与发布划分 | 精读：数据集构建部分、图 5–6 | 全文、官方 README |
| [NuClick](https://arxiv.org/abs/2005.14511) | Medical Image Analysis 2020 | 有代码 | 人工单细胞掩膜与合成重叠图的区别 | 精读：Cell dataset、评估指标与交互输入部分 | 全文 |
| [Segmentation of Multiple Myeloma Plasma Cells in Microscopy Images with Noisy Labels](https://arxiv.org/abs/2111.05125) | SPIE Medical Imaging 2022 | 参赛方法论文 | 明确记录 SegPC 半自动掩膜及噪声 | 精读：数据介绍、图 1–2、评测规则 | 全文 |
| [Multimarginal Wasserstein Barycenter for Stain Normalization and Augmentation](https://arxiv.org/abs/2006.14566) | MICCAI 2020 | 主会 | Lab 分布距离、可控颜色插值、配对扫描评估 | 精读：第 2–4 节 | 全文 |
| [Benchmarking Neural Network Robustness to Common Corruptions and Perturbations](https://arxiv.org/abs/1903.12261) | ICLR 2019 | 标准鲁棒性基准 | 固定图像、分级扰动、性能曲线 | 读方法和实验设置 | 全文 |
| [Prototypical Networks for Few-shot Learning](https://arxiv.org/abs/1703.05175) | NeurIPS 2017 | 经典方法 | support/query、每类 K-shot、原型定义 | 读方法和实验设置 | 方法与实验设置 |
| [Understanding Contrastive Representation Learning through Alignment and Uniformity…](https://arxiv.org/abs/2005.10242) | ICML 2020 | 理论与实证方法 | 特征稳定性与表征坍塌的区分 | 读方法和实验设置 | 摘要与方法 |

## 关键论文卡片

### 1. [DinoBloom](https://arxiv.org/abs/2404.05022) · MICCAI 2024

- **做了什么**：从 DINOv2 权重继续自监督训练，移除 global-local crop loss；下游使用冻结特征进行细胞分类和患者级 AML 分型。它没有报告定量语义分割基准。
- **实验设置**：Acevedo 整库不参加自监督预训练；BMC 和 AML-Hehr 分出 80%/20%，仅训练部分参与预训练。AML-Hehr 明确按患者划分；BMC 在 DinoBloom 中未明确写成患者划分。分类采用 1-NN、20-NN 和 LogisticRegression；指标包括加权 F1、balanced accuracy。AML 使用 ABMIL，报告五折结果。模型训练使用 8 张 A100 40GB，作者报告性能峰值在 4,000–8,000 步附近；未报告多次独立预训练种子。
- **作者报告的关键数字**：DinoBloom-G 在 Acevedo 的线性探针加权 F1 为 91.8%、balanced accuracy 为 86.6%；在 AML-Hehr 的 ABMIL 加权 F1 为 93.1±2.5%。这些不是目标域零标注分类成绩。
- **作者说明或原文可直接核到的局限**：LA 当时尚未公开；AML-Hehr 的数据规模在文内矛盾；外测分类类别数也不统一。
- **代码**：[marrlab/DinoBloom](https://github.com/marrlab/DinoBloom)。
- **最相关部分**：第 2–3 节、图 1、表 1–3，以及以下代码核对。

#### Q1：原论文的 13 个数据集到底是什么

下表数量为**论文报告的汇总规模，不是经过统一去重后的实际预训练输入数**。

| 原论文条目 | 论文报告数量 | 原貌与公开情况 | 对应本地记录 |
|---|---:|---|---|
| BMC | 171,373 | 骨髓单细胞，21 类；公开。原始 Blood 论文另报 171,374 | `bmc`，本地为第三方 HF 重打包 |
| AML-Hehr | 图 1、下游部分为 101,949；数据介绍为 81,214 | 患者级 AML 亚型标签；公开 TCIA 版本为 189 人、81,214 图 | `aml-hehr` |
| LA / LabAnonymous | >40,000 | 当时未公开的实验室队列 | 后续 MLL23 原文明确将 DinoBloom 列为先前使用者；不能视为独立外域 |
| AML-Matek | 18,365 | 外周血单细胞，15 类；公开 | `aml-matek` |
| Acevedo | 17,092 | **整库留作外测，不参与预训练**；公开 | `acevedo-pbc` |
| Raabin-WBC | 10,175 | 双专家一致分类裁剪图；数量对应发布训练分支 | `raabin-wbc` 的训练裁剪分支 |
| NuClick | 2,933 | 重叠白细胞合成数据；计数口径有问题，见下 | `nuclick-wbc` |
| Warty pig | 2,871 | 动物血细胞，包含裁剪图及增强版本；公开 | `warty-pig` |
| LISC | 2,263 | 论文计数包含增强版本；不能当作这么多独立原图 | `lisc` |
| Chula | 706 | 红细胞视野/分割数据；不是 706 张独立 WBC 单细胞图 | 当前 48 张数据集卡片中未见对应条目 |
| SSLSeg | 图 1 为 400；正文为 300 | 原发布为 Dataset 1 的 300 图加 Dataset 2 的 100 图 | `sslseg` |
| BCCD | 364 | 血细胞视野及检测框；公开 | `bccd` |
| Aslan | 100 | 红白细胞视野及检测标注；公开 | `aslan-bcdd` |

因此，“13 个公开数据集全部参加预训练”不准确：**13 是汇总队列数，其中 Acevedo 留出，LA 当时未公开**。当前 README 的公开数据目录又加入了 KRD-WBC、White-Blood-Cell-dataset 等；这个目录不能直接替代原论文训练清单。

还有两个计数区别：

- 本地 NuClick 笔记记录的是 1,470 张输入图和 1,463 份掩膜，合计恰好 2,933 项；原 NuClick 论文则描述 2,689 张合成重叠图。**不能据此认定 DinoBloom 实际把掩膜当输入训练，也不能把 2,933 当作已核实的独立输入图数**，仍缺训练文件清单。
- MLL23 发布论文说明先有 41,906 图，再删除重复图得到 41,621 图，后者与本地一致；作者还明确说有同一细胞的不同焦点或裁剪版本。这解释了部分规模差异，也说明仅按文件名隔离不够。

#### 官方增强参数：必须区分论文描述和当前代码

核对了官方仓库的 [custom.yaml](https://github.com/marrlab/DinoBloom/blob/main/dinov2/configs/train/custom.yaml)、[train.py](https://github.com/marrlab/DinoBloom/blob/main/dinov2/train/train.py)、[augmentations.py](https://github.com/marrlab/DinoBloom/blob/main/dinov2/data/augmentations.py)、[transforms.py](https://github.com/marrlab/DinoBloom/blob/main/dinov2/data/transforms.py) 和 [ssl_meta_arch.py](https://github.com/marrlab/DinoBloom/blob/main/dinov2/train/ssl_meta_arch.py)。

当前 `custom.yaml` 选择 `data_transform: "default"`，训练入口因此使用 `DataAugmentationDINO`，不是名称更像血液学定制版的 `DataAugmentationHEMA`。

| 增强项 | 当前默认训练路径中的设置 |
|---|---|
| 全局视图 | 两个；RandomResizedCrop 输出 224×224，面积范围 `[0.32, 1.0]`，BICUBIC |
| 翻转与旋转 | 水平翻转 p=0.5；垂直翻转 p=0.5；固定旋转 90° 的 RandomApply p=0.5 |
| ColorJitter | brightness=0.4、contrast=0.4、saturation=0.2、hue=0.1；整体 p=0.8 |
| RandomGrayscale | p=0.2；代码中确实启用，不能根据旁边“不用 grayscale”的注释判断 |
| Solarize | 第二个全局视图，threshold=128、p=0.2 |
| GaussianBlur 调用参数 | 第一全局视图 p=1.0，第二全局视图 p=0.1；kernel=9，sigma 范围 `[0.1, 2.0]` |
| 局部视图 | 配置写 `local_crops_number: 1`，注释称“1 表示不使用 local crops”；实际仍生成一个局部视图 |
| 局部损失 | `ssl_meta_arch.py` 仅在 `n_local_crops > 1` 时累计局部 DINO loss，故上述配置关闭的是局部损失 |
| 标准化 | ToTensor 后采用 ImageNet 均值、标准差 |

**GaussianBlur 有额外实现差异**：该仓库包装器将传入的 `p` 改为 `1-p`，再交给 `RandomApply`。按当前代码静态解释，第一全局视图的实际模糊概率为 0，第二为 0.9，和调用参数表面的含义相反。本次未运行验证，也未获得发布权重训练时的固定提交与日志，因此不能认定历史权重一定按当前实现训练。

仓库还保留另一套 HEMA 增强：ColorJitter 为 `(0.3, 0.2, 0.3, 0.15)`、p=0.8，灰度化 p=0.1，并增加随机角度旋转；它不是当前 `custom.yaml` 的默认选择。

#### BMC、AML-Hehr 的划分与泄露边界

| 数据 | 原文或发布协议 | 本地版本与尚缺证据 |
|---|---|---|
| BMC | DinoBloom 写 80:20。BMC 原始 Blood 论文明确采用**按类别分层的随机图像划分**及五折评估，不能称为患者隔离 | 本地 HF 是训练 137,093、验证 17,146、测试 17,135，与 DinoBloom 不同；缺 DinoBloom 的逐图划分名单 |
| AML-Hehr | DinoBloom 写患者级 80:20，另报告 ABMIL 五折结果 | TCIA 和本地均为 189 人、81,214 图；论文下游部分另写 242 人、101,949 图。80:20 与五折如何衔接，当前材料不足以完全复原 |
| Raabin | DinoBloom 数量对应公开训练裁剪分支 | 不能把 TestA、TestB、原视野及其裁剪混在一起，再按数据集名称判断未见过 |
| MLL23 | 原始发布论文说明该数据先前用于 DinoBloom | 不能作为 DinoBloom 完全未见的外部预训练域；仍缺历史逐图暴露清单 |

本地笔记已记录 BMC 有一组完全相同像素跨训练与测试；这与“采用发布划分”是两件事，不能因沿用发布划分就忽略已知重复。

### 2. [Benchmarking Self-Supervised Learning on Diverse Pathology Datasets](https://openaccess.thecvf.com/content/CVPR2023/papers/Kang_Benchmarking_Self-Supervised_Learning_on_Diverse_Pathology_Datasets_CVPR_2023_paper.pdf) · CVPR 2023

- **做了什么**：比较 MoCo v2、SwAV、Barlow Twins、DINO，并研究病理预训练数据和增强。提出 RandStainNA 的 GMM 版本。
- **实验设置**：预训练数据来自 TCGA，另比较加入 TULIP；下游包括 BACH、CRC、PCam、MHIST 分类和 CoNSeP 核实例分割。表 7 的增强消融使用 **Barlow Twins**，预训练 200 个 ImageNet epochs，CoNSeP 使用 1× 微调日程。分类报 top-1，实例分割报 mPQ。
- **作者报告的关键数字**：表 7 中，RandStainNA-GMM 配合弱 ColorJitter 和灰度化取得 mPQ 51.61；强 ColorJitter 对应 50.51。
- **作者自己的发现与边界**：强 ColorJitter 会产生不真实颜色并降低表现；**RandomGrayscale 却有帮助**。这个增强消融不是对血细胞 DINOv2 的直接实验，不能扩大成“灰度化普遍有害”或“所有医学 SSL 都应删掉颜色增强”。
- **代码**：[作者项目页](https://lunit-io.github.io/research/publications/pathology_ssl)。
- **最相关部分**：第 3.2、5.6 节、图 3、表 7。

### 3. [Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11) · MICCAI 2021

- **做了什么**：将图像转换为光密度，再用 SNMF 分离染色基底与浓度；混合源域、目标域染色基底，保留源图空间结构与标签。
- **方法细节**：

  \[
  V=-\log(I/I_0)=WH,\quad I_0=255
  \]

  \[
  W^*=\alpha W_s+(1-\alpha)W_t,\quad \alpha\sim U(0,1)
  \]

  \[
  H^*=sH_s,\quad s\sim U(1-\delta,1+\delta),\qquad
  I^*=I_0\exp(-W^*H^*)
  \]

  H&E 使用两个基底，骨髓染色使用 methylene blue、eosin、azur 三个基底，不能直接照搬固定二通道 H&E 分解。
- **实验设置**：CAMELYON17 五中心，单中心训练、跨中心测试，ResNet50，AUC；AdamW、学习率 0.001、batch 32、100,000 步，δ=0.2。自建 Hema 包含来自两中心的 595 张 WSI；M1 的 21,048 个视野训练，M2 的 311 个视野测试，662,988 个细胞标注。Mask R-CNN/ResNet50，SGD、学习率 0.02、batch 4、12 epochs，δ=0.5；报 box/mask AP。未见独立种子数说明。
- **作者报告的关键数字**：CAMELYON17 平均 AUC 从无颜色处理的 0.838 到 0.956；Hema mask AP 从 49.6 到 52.1。
- **方法边界**：**训练时使用无标签目标域图像提取的染色矩阵**。作者称其 unsupervised domain generalization，但它不等于完全不接触目标域的迁移协议。Hema 为自建队列，本次未核到公开下载。
- **代码**：本次未核到作者公开实现。
- **最相关部分**：第 2 节公式、第 3.1–3.2 节、表 1 的 W/H 消融和表 2。

### 4. [SADA](https://arxiv.org/abs/2412.02976) · 所读版本 arXiv 2024

- **做了什么**：染色增强、同一图像不同染色版本的局部特征对齐，以及监督对比学习；先学习表征，再训练分类器以处理类别不平衡。
- **方法细节**：Beer–Lambert 转换后用 SNMF 求 \(W,H\)；在 mini-batch 中对染色矩阵 \(W\) 做 k-means，从其他簇取 \(W_t\)。按每个浓度通道的第 99 百分位缩放：

  \[
  H_s'=H_s\frac{P_{99}(H_t)}{P_{99}(H_s)},\qquad
  I_s'=255\exp(-W_tH_s')
  \]

  局部对齐比较原图与迁移图**同一空间位置**的归一化特征；监督对比学习使用多个染色版本的平均特征作 anchor。
- **实验设置**：Acevedo-20、Raabin-WBC、LDWBC、Zheng-18，统一五类成熟白细胞；四个公开域逐一留出测试，另用 SYSU3H 私有域外测。ImageNet 初始化 ResNet50；对照 ERM、CORAL、Mixup、SelfReg、BoDA。Adam 学习率 5×10⁻⁵，两个训练阶段各 4,000 步，各域 batch 32；采用 SWAD 式权重平均，报告三次试验。指标为 macro-F1、micro-F1。
- **作者报告的关键数字**：四域平均 macro-F1，SADA 68.6±0.2，ERM 63.2±1.5，BoDA 64.7±0.2。
- **方法边界**：这里的“对齐”不是计算数据集间的一个标准染色距离；它包括染色矩阵聚类和特征损失。SYSU3H 不是公开数据。文中的超参数与目标域成绩关系仍需结合代码进一步核查，不能直接借目标测试成绩选参数。
- **代码**：[AnoK3111/SADA](https://github.com/AnoK3111/SADA)，地址由论文给出；本次未完成实现逐项核对。
- **最相关部分**：第 III-A–III-D、IV-A–IV-D 节、表 I–III。

### 5. [DINOv3](https://arxiv.org/abs/2508.10104) · arXiv 2025

- **做了什么**：用 Gram anchoring 稳定密集特征，同时评估冻结表征的分类、分割、匹配等任务。
- **实验设置**：分类的主要线性协议使用最终层归一化后的 CLS 特征；大数据集训练线性层，小型 Fine-S 集合使用 LogisticRegression。附录 D.7 的 SGD 线性评估为 momentum 0.9、batch 1024、10 epochs，并扫描学习率和 weight decay。分割在 ADE20k、VOC12、Cityscapes 上使用**冻结 patch 特征＋可训练 BN＋线性分类器**，报 mIoU；AdamW 学习率扫描 `{1e-4,3e-4,1e-3}`，weight decay 扫描 `{1e-4,1e-3}`。
- **作者报告的关键数字**：表 3 的 DINOv3-7B 密集线性探针，ADE20k mIoU 55.9、Cityscapes 81.1、VOC 86.6；输入按约 1,024 个 patch tokens 对齐，patch 16 模型用 512×512。
- **协议边界**：训练了分割头和 BN，因此不是零标注分割。第 7.3 节的零样本分类和开放词汇分割使用额外文本对齐的 **dino.txt**，不能套到普通 DINOv3 视觉权重上。未查到该文统一定义的 5-shot 血细胞分类/分割协议。
- **代码**：[facebookresearch/dinov3](https://github.com/facebookresearch/dinov3)。
- **最相关部分**：表 3、第 7.3 节、附录 D.1、D.7；不要把不同分割头的设置混用。

### 6. [RedDino](https://arxiv.org/abs/2508.08180) · MICCAI 2025

- **做了什么**：比较单红细胞和视野 patch 预训练，基于 DINOv2 调整局部裁剪、增强、KoLeo 和 centering。
- **实验设置**：作者收集 18 个数据集；比较单细胞与 224×224 非重叠 patch，最终训练使用约 125 万 patch。两个 A100 80GB，2,000 步；S/B/L 的 batch 分别为 512/384/256。冻结特征用 LogisticRegression、1-NN、20-NN。Elsafty 的四来源采用**一个来源训练、其他来源测试并轮换**；Chula、DSE 做五折分类。指标为加权 F1、balanced accuracy、accuracy。
- **作者报告的关键数字**：Elsafty 跨来源线性探针中，RedDino-L 加权 F1 88.5±5.5、balanced accuracy 89.1±5.2。
- **作者说明的局限/失败**：局部 crops 会降低分类表现；KoLeo 会妨碍该 RBC 设置。正常红细胞相近、类别界限模糊，仍有难区分类。正文讨论颜色和采集差异，但没有单独完成“染色距离导致性能下降”的因果验证。
- **代码**：[Snarci/RedDino](https://github.com/Snarci/RedDino)。
- **最相关部分**：第 3.1–3.3 节、图 2、表 1–2。PCA 图展示不是定量分割基准；没有报告统一 5-shot 分割协议。

### 7. [Can You Trust Frozen Hematology Foundation Models under Acquisition Shift?](https://arxiv.org/abs/2608.25148) · HemaRAI 2026

- **做了什么**：审计冻结血细胞、病理和通用视觉编码器的跨采集域分类、校准、模型排名和类别先验变化。
- **实验设置**：15 个冻结编码器；Acevedo/BloodMNIST 的五类 WBC 为源域，Matek、MLL23、Raabin 为目标域，另有反向迁移。源域标准化后训练 L2 LogisticRegression，并对照 1-NN；统一 224 输入，另检查分辨率敏感性。报告五个源域划分、macro-F1、每类召回、ECE/NLL/Brier、bootstrap 区间。
- **作者报告的关键数字**：表 1 中，DinoBloom-L 源域 macro-F1 为 0.997，在 MLL23 为 0.552；RedDino 在 MLL23 为 0.704。它们是该文特定预处理、标签映射与探针下的结果。
- **作者自己的局限**：目标域对 DinoBloom 有预训练暴露；患者 ID 不完整，使用图像级划分；采集域还同时改变分辨率、设备、处理和类别分布，不能把差距全部解释为染色。
- **代码**：[项目页](https://jaishrm07.github.io/hematology-fm-robustness/)；本次未核到完整可复现代码与配置。
- **最相关部分**：第 3–5 节、附录 A.9、A.12、A.14。作者注明 workshop oral，不能记成 MICCAI 主会 oral。

### 8. [Improving the generalizability…with few-shot domain adaptation](https://pmc.ncbi.nlm.nih.gov/articles/PMC11648780/) · JPI 2024

- **做了什么**：源域训练 EfficientNet，目标域用少量人工标签适配，并对照颜色标准化、是否微调、只调头和混合来源适配。
- **实验设置**：Barcelona/Acevedo 和 Munich 2019 为源域，八个数据来源为目标域；合并成六类。源域 batch 16、学习率 1e-4、15 epochs，Adam、LabelSmoothingCrossEntropy。每个大目标数据集取 100 图，小数据集取约十分之一；适配集内部做三折交叉验证选参数，剩余目标图测试。不是固定“每类五张”。采用 Reinhard 式颜色统计变换。
- **作者报告的关键数字**：表 5 跨数据集平均 accuracy，完全不微调为 0.59，微调但不作颜色变换为 0.84，完整流程为 0.89。
- **作者自己的发现与边界**：提升主要来自微调，颜色处理的贡献较小。原文将 lαβ 与 CIELAB 混称，落实实现时应以代码确认具体空间，不能把两者当成严格同义词。未见独立随机重复种子数说明。
- **代码**：[mc2295/WBC_Generalization](https://github.com/mc2295/WBC_Generalization)。
- **最相关部分**：Material and methods、表 3、表 5、附录 C–D。它提供的是血细胞少标注域适配先例，不是统一 5-shot 标准。

### 9. [RandStainNA](https://arxiv.org/abs/2206.12694) · MICCAI 2022

- **做了什么**：统计训练图在 Lab、HSV、HED 空间中各通道的均值和标准差，拟合其分布；随机采样虚拟模板，再按模板作归一化。不是 SNMF，也不是 Beer–Lambert 染色矩阵插值。
- **实验设置**：NCT-CRC-HE-100K-NONORM 按 80:20 训练/验证，CRC-VAL-HE-7K 外测；去掉背景后做八类分类，比较六种骨干。MoNuSeg 用 CIA-Net 分割，报 Dice、IoU。比较不同空间、强弱 stain augmentation 和 normalization；每组做三次随机运行。
- **作者报告的关键数字**：ResNet50 外部分类 accuracy，baseline 为 72.07%，完整 RandStainNA 为 94.45%；MoNuSeg Dice 为 0.7802。
- **作者说明的局限**：固定模板归一化覆盖范围有限，任意增强可能产生不真实颜色。这里的数据是 H&E 组织，统计范围不能直接当成血细胞的物理染色先验。
- **代码**：[yiqings/RandStainNA](https://github.com/yiqings/RandStainNA)。
- **最相关部分**：第 2–3 节；图 4 展示染色统计分布，但 UMAP 本身不是数据集距离标量。

### 10. [WBCAtt+](https://arxiv.org/abs/2605.19692) · 2026

- **做了什么**：在 PBC 的五类成熟 WBC 上补充形态属性和像素语义标注。
- **实验设置/标注**：作者报告 10,298 图、11 个属性；像素类别为红细胞、胞质、细胞核、血小板、空泡，另有其他/背景。**先人工标 2,000 图，训练 CNN 生成剩余图的初始掩膜，再逐图人工修正**。有生物医学背景标注员修订、研究人员复核，每图至少经两人检查；不能写成每张图都由病理医生从零手绘。
- **作者报告的关键数字**：在另选的 2,000 图重复标注中，掩膜一致性 κ=97.48%，不同标注者修订掩膜间 mIoU=94.64%。
- **方法边界**：它属于有人工修订与质控的半自动真值，不能与未复核模型伪标签混为一类；同时也不属于全量纯手绘。图像来自 Acevedo，不能把二者设为独立来源的训练和外测。
- **代码**：[apple2373/wbcattplus](https://github.com/apple2373/wbcattplus)。
- **最相关部分**：第 3.1–3.2 节、附录 A.2–A.3。

## Q3：颜色距离、恢复实验与合成偏移，文献实际支持什么

**没有查到血细胞领域统一公认的一个“染色距离分数”，也没有查到完整验证“颜色距离越大→零标注迁移越差→迁移染色必然恢复”的统一基准。** 可以借用的组件如下，不能把它们拼接成已经被文献证明的完整结论。

| 问题 | 文献已有做法 | 能说明什么，不能说明什么 |
|---|---|---|
| 描述真实颜色分布 | RandStainNA：Lab/HSV/HED 各通道均值、标准差及其分布；Kang：联合统计的 GMM | 可描述颜色统计差异；不能自动排除细胞类别比例、背景比例和曝光差异 |
| 比较颜色分布距离 | [Nadeem 等](https://arxiv.org/abs/2006.14566)：Lab 空间的 Wasserstein 距离与重心插值 | 有直接病理先例；不是已统一验证的 WBC 染色距离 |
| 描述染色基底差异 | Stain Mix-Up、SADA：估计 \(W,H\)，混合或替换 \(W\)，保留/缩放 \(H\) | 有可解释参数；基底有排列、尺度不唯一性，未经匹配不能直接比较矩阵差 |
| 检查颜色处理是否改变输出 | Stain-invariant SSL：同一测试图作多模板、多归一化版本，比较分类成绩、预测一致率和特征变化 | 更接近隔离同一图像的颜色敏感性；预测一致也可能“一直错”，须与准确率一起读 |
| 检查跨域处理贡献 | JPI 2024：颜色处理、目标域微调及两者组合的消融 | 可区分部分贡献；该文结果并非“颜色处理贡献最大” |
| 生成可控染色变化 | Stain Mix-Up 的 \(W\) 插值系数、\(H\) 浓度缩放；Wasserstein 分布插值 | 提供连续控制量；参数变化量不等于真实医院间差异大小 |
| 固定图像、分级扰动 | ImageNet-C：同一图像、不同扰动类型和严重度，记录性能变化 | 可借评测结构；自然图像扰动不是血细胞染色模型 |

三条直接影响解释的证据：

1. **强 ColorJitter 与灰度化要分开。** Kang 的表 7 支持其病理设置下强 jitter 不如弱 jitter，却同时发现灰度化有效。
2. **归一化不保证恢复。** Tellez 等在四类病理任务、九中心上比较 152 组设置，每组五次初始化，共 760 个分类器；作者发现颜色增强很关键，最佳综合表现并不要求染色归一化。该文是 CNN 监督分类，不能直接扩展到血细胞 DINO。
3. **“只改颜色”仍需检查语义。** 血细胞颗粒、胞质和染色质颜色本身可承载类别信息；Stain Mix-Up/SADA 的结构保持假设并不证明任意 \(W,H\) 变化都保持诊断标签。

ΔE、MMD、Fréchet 距离、数据来源分类器准确率都可以作为一般分析工具，但本次没有找到足以将其称为“血细胞同行标准染色指标”的直接证据。特征域分类器还能利用形状、背景和分辨率，不能直接解释成颜色探针。

## Q4：0-shot、5-shot 与冻结特征评估的口径

| 名称 | 可明确采用的含义 | 和指定论文的对应关系 |
|---|---|---|
| 源域训练头、目标域零标注迁移 | 源域标签训练线性头/建立检索库；目标域不提供适配标签 | SADA、2026 冻结模型审计及 RedDino 跨来源分类都有相关先例；最好写“跨域零标注迁移” |
| kNN / 原型分类 | 用带标签 support/reference 建检索库或类原型；预测 query | 不训练梯度参数，也仍然用了 support 标签；目标域 support 非空时，不能称目标域 0-shot |
| 5-shot 分类 | 每类五个带标签 support，query 与 support 分离；说明调头、原型还是全模型微调 | 指定三篇基础模型论文没有提供统一五样本协议；JPI 2024 是每域≤100图，不是每类五图 |
| 源域分割头直接测目标域 | 源域像素标签训练头，目标域无像素标注适配 | 可以定义为跨域零标注分割迁移；不等于“从未用过任何分割标签” |
| 5-shot 分割 | 必须说明五张视野、五个细胞实例，还是每类五张有该类的图；说明 support 掩膜及 query 单位 | 没查到 DinoBloom、RedDino、DINOv3 可直接照抄的统一血细胞协议 |
| 文本零样本分类/分割 | 用文本类别语义匹配图像特征 | DINOv3 第 7.3 节是额外文本对齐的 dino.txt；普通视觉权重不自动具备该能力 |

原型的经典定义是每类 support 特征的均值；原论文采用距离分类。**L2 归一化、cosine 与欧氏距离、标准化统计来自哪里，都需要明确**，不能把它们统称“同一个原型基线”。

以下区别决定能否与前作对齐：

- DinoBloom 的 Acevedo “外测”表示编码器没有用 Acevedo 预训练，不表示下游分类没有使用 Acevedo 标签。
- DINOv3 的密集线性探针训练 BN 和分类层；与只在冻结特征上作最近原型匹配，训练量不同。
- RedDino 的跨来源协议是“一来源训练、其余来源测试”；不能误写成“三来源训练、一来源测试”。
- 本次未查到统一的少样本分割指标口径。语义任务常报每类 IoU、mIoU、Dice；实例任务还报 AP、PQ、AJI。合并所有实例后计算前景 Dice，不能替代实例分割成绩。

## Q5：候选评估数据集的标注来源核实

这里核实的是**标注怎么来、原始任务是什么**，不替研究员决定数据集用途。  
“专家人工”包括明确的专家人工标注或专家复核；“人工修订”单列；“未核清”不表示它一定是伪标签。

### 分类候选

| 数据集 | 原始来源与任务 | 标注来源核实 | 与本次分工相关的事实 |
|---|---|---|---|
| Acevedo PBC | [Data in Brief 2020](https://doi.org/10.1016/j.dib.2020.105474)、[发布页](https://data.mendeley.com/datasets/snkd93bnjr/1)；单细胞分类 | **专家人工**：发布页明确为 expert clinical pathologists | 原包八组；五类成熟 WBC 子集与 WBCAtt/WBCAtt+ 共用母图。DinoBloom 的 10/11 类表述与原包八组不一致 |
| AML-Matek | [NMI 2019](https://doi.org/10.1038/s42256-019-0101-9)、[TCIA](https://www.cancerimagingarchive.net/collection/aml-cytomorphology_lmu/)；形态分类 | **专家人工**；部分图由第二标注者复标，并有同一标注者间隔复标记录 | 发布者报告 200 人、18,365 图、15 类；是 DinoBloom 预训练来源 |
| BMC | [Blood 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8602932/)；骨髓形态分类 | **专家人工**：经验丰富的细胞形态学人员判定类别 | 原研究为图像级随机分层评估；本地 HF 划分不同，不能直接复用前作成绩 |
| Raabin-WBC | [Scientific Reports 2022](https://pmc.ncbi.nlm.nih.gov/articles/PMC8782871/)；分类、定位及部分分割 | **专家人工**：双标子集要求两位专家一致 | 训练 10,175，TestA 4,339；TestB 2,119，**仅中性粒细胞与淋巴细胞**，不是完整五类测试集 |
| KU-Optofil PBC | [Scientific Data 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13005019/)；13 类分类 | **专家人工**：正文为两名资深实验室技师独立标注，第三人仲裁；不是摘要所称身份即可替代正文 | 同时发布图像级与患者级划分；本地患者表应与图像目录分开解释 |
| MLL23 | [Scientific Data 2025](https://doi.org/10.1038/s41597-025-06223-x)；18 类分类 | **专家人工**：每图由五位 MLL 专家之一标注；不是每图五人共识 | 发布去重后 41,621 图；仍存在同细胞不同焦点/裁剪。原文明确列 DinoBloom 为先前使用者 |
| HRLS | [Scientific Data 2023](https://doi.org/10.1038/s41597-023-02378-7)；九类分类 | **人工、专家监督**：训练过的标注者人工分类，领域专家监督；模型误分类的 530 图另由专家复核 | 原文报告 78 人、16,027 单细胞图；不要写成全量双专家独立标注 |
| MDS-BM | [Scientific Data 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12635297/)；骨髓分类 | **人工、专家复核**：技师初标，资深专家复核，分歧再交第三专家；无法达成共识者排除 | 自动检测与裁剪不等于伪类别标签。摘要写 27 类，正文与本地目录为 32 类 |
| BMCD-FGCD | [SCKansformer](https://arxiv.org/abs/2406.09931)；细粒度分类 | **专家人工**：作者称三位具有二十年以上经验的医生标注 | 作者报告训练 73,877、测试 18,458；本地笔记记录跨划分完全重复，类别码也不能按表格行号猜译 |
| CytologIA | [官方发布页](https://www.data.gouv.fr/datasets/cytologia)；23 类血细胞识别，带定位框 | 临床来源明确：19 个法语中心提供并分类；**该页未充分说明逐图独立复核流程** | 不是已发布好的统一单细胞分类裁剪基准；同视野全部框须同组。本地笔记记录跨划分重复 |
| WBCBench 2026 | [原论文](https://arxiv.org/abs/2604.10797)、[当前发布卡](https://huggingface.co/datasets/Xin-Tian/wbcbench2026)；13 类分类及退化配对 | **专家人工**：发布卡说明经验丰富的血液病理专家标注，疑难样本由五人讨论 | 当前版本报告 55,002 原图和 46,714 退化图。`patient_hash` 是**病例/血片号**，不是严格患者 ID；发布卡明确存在同一人在不同划分 |
| Blood5 2026 | [Zenodo 发布页](https://zenodo.org/records/21628834)；五类分类 | **未核清**：页称 self-collected，但没有给出足以确认专家标注身份与复核流程的材料 | 同包附送 Zheng 分割数据，不能把其“专家掩膜”说明移用到 Blood5 分类标签；本地笔记记录 447 组训练/测试完全重复 |
| C-NMC 2019 | [TCIA 原发布](https://www.cancerimagingarchive.net/collection/c-nmc-2019/)；ALL/正常二分类 | **专家人工**：发布页明确 expert oncologist | 官方训练、初赛、决赛分别列不同受试者；最终测试标签不公开。使用本地可得标签的范围须区分 |
| LeukemiaAttri | [MICCAI 2024](https://papers.miccai.org/miccai-2024/020-Paper4180.html)；检测与形态属性预测 | **专家人工＋几何迁移＋人工检查**：高质量子集由两名血液学人员标注，再跨倍率/设备转移并检查、补标 | 不是像素分割 GT。多条件下可能是同一物理细胞，不能随机拆开成独立训练/测试样本 |

### 分割候选

| 数据集 | 原始来源与任务 | 像素标注来源核实 | 与本次分工相关的事实 |
|---|---|---|---|
| Raabin-WBC GT 包 | [原文：Ground truths of nucleus and cytoplasm](https://pmc.ncbi.nlm.nih.gov/articles/PMC8782871/)；核/胞质分割 | **专家参与的半自动流程**：核用 Easy-GT 阈值分割并允许专家调节；全细胞由专家用光笔描绘，胞质由全细胞减核得到 | 发布者报告 1,145 个细胞；其中 218 个嗜碱细胞只有全细胞 GT，不能当作同样完整的核/胞质标签 |
| KRD-WBC | [Mendeley 原始发布](https://data.mendeley.com/datasets/jzdj6h7gms/2)；分类与分割 | **未核清标注者身份及掩膜生成流程**；页面仅明确原图与对应 GT | 发布 v2 为 600 对；不能因命名 GT 就称为专家纯手绘 |
| SSLSeg / Zheng Dataset 1 & 2 | [官方仓库](https://github.com/zxaoyou/segmentation_WBC)、[Micron 2018](https://doi.org/10.1016/j.micron.2018.01.010)；WBC 分割 | **专家手工描绘分割 GT**，官方 README 明确说明 | 300+100 图，核/胞质/背景。仓库另附算法预测结果，不能误作 GT；分类标签部分由作者补写，**未请专家复核** |
| NuClick-WBC | [NuClick 原文](https://arxiv.org/abs/2005.14511)；交互式分割 | 母库为约 11,000 个**人工分割**的非重叠 WBC；随后合成重叠图。所读段落未充分明确全部母库标注者资质 | 原论文报告 2,689 张合成图；本地发布子包数量不同。交互点击是额外信息，不能把有点击成绩写成无提示分割 |
| WBC Segmentation / BCCD 核分割 | [发布仓库](https://github.com/arbackes/White-Blood-Cell-dataset)；核分割 | 本次未核实像素 GT 的专家身份、独立复核和生成流程 | 本地 367 对；掩膜目标是核，不能当作全细胞。与 BCCD 大量共享原图 |
| WBCAtt Plus | [原文第 3.2 节](https://arxiv.org/abs/2605.19692)；多组件语义分割 | **人工初标＋CNN 初稿＋逐图人工修订及复核** | 不是未复核伪标签，也不是全量纯手绘；五个前景类别不能合并后仍声称评测了同一任务 |
| SegPC 2021 | [原始挑战论文](https://doi.org/10.1016/j.media.2022.102677)、[参赛论文的标签审计](https://arxiv.org/abs/2111.05125)；浆细胞实例分割 | **半自动掩膜**：专家选定目标细胞，算法产生核，Local Graph Cut 产生胞质；参赛论文明确展示噪声 | 后一条流程证据来自参赛论文，不能冒称已在原挑战全文逐项复核。公开测试图无 GT；本地训练/验证有实例掩膜 |
| PCMMD | [Scientific Data 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC11772599/)；浆/非浆细胞检测，附分割数据 | 类别与框由专家两组互相复核；分割使用 **AnyLabeling**。正文未充分说明像素轮廓是否逐图从零手绘、是否使用其模型辅助功能 | 不能从“用了 AnyLabeling”推出一定用了 SAM，也不能把专家框标注证明扩展为专家逐像素标注证明 |
| BM-Cells49 | [Figshare v2 原发布](https://doi.org/10.6084/m9.figshare.33238200.v2)；49 类实例分割，兼分类/检测 | 发布者称 **expert instance-segmentation annotations**；尚缺详细标注、模型辅助和复核流程说明 | 发布者报告 487 人、2,466 图，并称提供官方五折；本地为 27,587 个实例。不能仅凭摘要式说明认定全量纯手绘 |
| UNIVALI 2026 | [Zenodo 原发布](https://zenodo.org/records/17743609)；页面主述分类及 YOLO 框导出 | **未核清专家身份和轮廓来源**；使用 Roboflow 不等于已证明 SAM 自动标注 | 页面称从 4,471 原图增强后再划分；本地 YOLO 包有多边形，与页面“bounding box”描述不一致。不能直接称原论文已验证的像素分割基准 |
| BBBC041Seg | [原发布仓库](https://github.com/Deponker/Blood-cell-segmentation-dataset)、[Tissue and Cell 2021](https://doi.org/10.1016/j.tice.2021.101653)；血细胞分割 | 仓库确认 1,328 原图及对应 GT；**原文全文未读到，专家身份与掩膜制作流程未核清** | 不能把 BBBC 原始检测/分类标签自动当成这一派生分割 GT 的来源证明；前景也不能直接解释成仅 WBC |

两个涉及数据独立性的补充事实：

- 本地查重笔记已记录 Acevedo 与 WBCAtt 共用 10,284 种完全相同像素内容，WBC Segmentation 与 BCCD 共用 364 种。重命名、换任务或重新发布不产生独立外域。
- WBCBench 当前发布卡明确纠正了原挑战论文的患者划分说法，并更新部分测试标签。当前数据成绩不能与旧榜单无条件直接比较。

## Gemini 已知的核实

- **DinoBloom：✓ 存在，需改正数据和评估表述。** 13 是汇总队列；Acevedo 不参加预训练，LA 当时未公开；并非所有条目都是独立 WBC 单细胞原图。局部损失确实移除，但当前配置仍生成一个局部视图。ColorJitter、RandomGrayscale、Solarize 在默认增强路径中保留。Acevedo 类数和 AML-Hehr 规模有文内不一致。
- **Stain Mix-Up：✓ 方法记忆基本正确，需补目标域访问条件。** 使用 OD、SNMF、染色矩阵插值和浓度扰动；骨髓实验是自建 Hema。它训练时使用无标签目标域染色矩阵，不是完全目标域不可见的协议。
- **SADA：✓ 存在，数据与方法大体记对。** 需要区分染色矩阵聚类、局部特征对齐、监督对比学习；不是提出一个标准数据集染色距离。SYSU3H 私有。检索到 2026 年 Information Fusion 记录，本次方法核对依据为 2024 年预印本。
- **DINOv3：✓ Gram anchoring、冻结 patch＋BN＋线性层的记忆正确。** 但这是有监督训练下游头；文本零样本来自 dino.txt，普通视觉权重不能直接继承该定义。没有核到统一五样本血细胞协议。
- **RedDino：✓ 存在且为 MICCAI 2025。** 定量评估集中于冻结特征分类；讨论局部裁剪、增强和颜色/采集差异，但没有报告统一五样本或定量分割基准。

## 跨领域

- **分布距离与最优传输**：[Wasserstein 染色论文](https://arxiv.org/abs/2006.14566)直接在 Lab 色彩分布间插值；可借“距离与路径”的定义。该文还用同组织不同扫描仪的数据评估，较跨类别、跨队列比较更接近固定内容的颜色变化。
- **鲁棒性曲线**：[ImageNet-C](https://arxiv.org/abs/1903.12261)固定图像及标签，按扰动类型和严重度评测；可借记录方式，不能借它来证明扰动符合染色物理。
- **表征稳定性与坍塌**：[Alignment and Uniformity](https://arxiv.org/abs/2005.10242)区分正样本对接近和整体表征分布。不同染色版本变近，单独看并不足以证明保留了分类信息。
- **少样本评估**：[Prototypical Networks](https://arxiv.org/abs/1703.05175)明确 support/query 和每类样本数；原型使用 support 标签，零样本原型则需要额外类别语义信息。“不反向传播”与“零标签”不是同一概念。

## 同行的实验常规

- **划分**：有患者身份时按患者/血片组织评估；但公开 WBC 工作确实常见图像级划分。BMC 原论文是随机图像分层划分，AML-Hehr 的 DinoBloom 协议是患者级；必须分别如实注明，不能统一美化成患者隔离。
- **指标**：DinoBloom、RedDino 报加权 F1 和 balanced accuracy；SADA、冻结模型跨域审计以 macro-F1 强调少数类。语义分割与实例分割分别报告 mIoU/Dice 和 AP/PQ/AJI，不能互换。
- **重复与不确定性**：SADA 三次试验，RandStainNA 三次随机运行，Tellez 五次初始化，冻结模型审计五个源域划分；DinoBloom 的 MIL、RedDino 的部分结果是交叉验证。**折间标准差不能写成独立预训练种子的标准差。**
- **基线与消融**：同一骨干、相同划分和训练量下比较原图、颜色处理、增强组件；Kang 分开检验强弱 jitter、灰度化和染色增强，JPI 分开检验颜色处理和目标域微调。对颜色机制的结论应来自这些对照，不能只由 UMAP、Grad-CAM 或跨数据集成绩差推出。

## 用过的检索词

- **本领域**：`DinoBloom`、`RedDino`、`blood cell foundation model stain shift`、`hematology ColorJitter grayscale`、`stain-aware domain alignment`、`white blood cell few-shot domain adaptation`、`Raabin TestA TestB`、各候选数据集名称及其原论文题目。
- **相邻领域**：`Stain Mix-Up`、`histopathology self-supervised color augmentation`、`Benchmarking Self-Supervised Learning Diverse Pathology`、`RandStainNA`、`stain-invariant self supervised learning`、`stain normalization augmentation Tellez`、`Beer-Lambert SNMF`。
- **抽象问题**：`acquisition shift frozen foundation models`、`color shortcut`、`Wasserstein stain distribution`、`common corruptions severity`、`alignment uniformity`、`prototypical networks support query`。

## 没查清的

1. **DinoBloom 发布权重的精确训练输入和历史配置**：尚缺固定版本的逐图清单、BMC/AML-Hehr 划分名单及训练日志；当前 `main` 分支不能完整证明历史权重配方。GaussianBlur 概率包装差异也尚未运行核验。
2. **DinoBloom 文内矛盾**：AML-Hehr 的 189/242 人、81,214/101,949 图，Acevedo 的 8/10/11 类，NuClick 和 SSLSeg 计数，以及 AML 80:20 与五折的衔接，没有足够材料全部还原。
3. **部分像素标签制作流程**：KRD-WBC、WBC Segmentation、BBBC041Seg 的专家身份与制作过程；BM-Cells49 的详细复核流程；PCMMD 是否启用 AnyLabeling 模型辅助；UNIVALI 多边形来源，均未完全核清。没有证据就不将它们标成纯专家手绘或纯自动伪标签。
4. **Blood5 分类标签资质**：公开发布说明不足以确认专家初标与复核，不能借同包 SSLSeg 的专家说明替代。
5. **统一五样本协议和染色距离标准**：本次未找到指定基础模型论文共同采用的血细胞 5-shot 分类/分割协议，也未找到可直接称为领域统一标准的染色距离。
6. **ColorJitter 的血细胞 DINO 因果证据**：找到了强 jitter 在组织病理 SSL 中不利的直接消融，以及血细胞模型调整增强的结果；没有找到足以预先证明“自然图像 ColorJitter 或 RandomGrayscale 普遍不适合血细胞”的系统实验。灰度化还有明确反向证据。

## 召回检查（lab 自动对照，Codex 事先看不到清单）

- 召回检查：Gemini 预先列的 3 篇里搜到 0 篇；没搜到：Unsupervised Cross-Domain Feature Extraction for Single Blood Cell Image Classification；Improved Domain Generalization for Cell Detection in Histopathology Images via Test-Time Stain Augmentation；Adaptive Stain Normalization for Cross-Domain Medical Histology（可能检索词偏了，也可能题目本来就记错了）
