---
round: R002
author: codex
model: gpt-6.1-sol
via: lab ask 20261218-005017-codex-search-R002
at: 2026-12-18 01:14
---
# R002 检索

## 一句话总结

**已有方法能分别改善局部空间表征、训练稳定性或染色鲁棒性，但本次没有查到同时证明“血细胞分类保持、分割增强、诊断性色彩保留”的现成续训配方。** 按“有顶会机制实证、可保留现有 ViT 骨干”筛出的两个机制候选是 **NeCo 的 patch 近邻排序一致性**和 **SimDINOv2 的显式 coding-rate 防坍缩目标**：前者有接近本次数据量的后续预训练，后者有同预算分类与分割对照；各自的证据缺口见卡片。DINOv3 的 Gram anchoring 则提供了保持空间关系的另一条明确依据。

本次检索支撑的决定是：在约 10 万张血细胞图上，哪些改动有可核实的机制、消融和续训依据，以及如何避免把其他配方变化混进对照。

检索日期：2026-12-18。先执行了 `lab lit local`，复用 [R001 检索记录](research/rounds/R001/search.md)，再使用联网题名检索、原文与官方仓库、`lab papers` 和 `lab lit search/verify`。以下数字均为**作者报告，参考，未本地验证**；计算量估算另行注明。未报告独立预训练种子数的，不把下游交叉验证或重复抽样当作预训练重复。

## 分诊表

| 论文 | 会议年份 | 档次 | 和我们的关系 | 建议 Gemini 怎么读 | 我读到 |
|---|---|---|---|---|---|
| [TIPSv2](https://arxiv.org/abs/2604.12012) | CVPR 2026，官方仓库注明 | 主会，有公开模型及推理代码 | iBOT++ 的直接来源；纯视觉适用性有缺口 | 精读：§3.1–3.4、表3–4、附录A.1–A.2、A.9 | 方法、实验、相关附录、官方README |
| [Near, far／NeCo](https://arxiv.org/abs/2408.11054) | ICLR 2025 | 主会，有代码 | 直接对 DINOv2 做密集后续预训练 | 精读：§3–4、表2、附录A.1、表7、表16 | 方法、实验、相关附录 |
| [Simplifying DINO via Coding Rate Regularization](https://arxiv.org/abs/2502.10385) | ICML 2025 | 主会，有代码 | 替换原型交叉熵及隐式防坍缩机制 | 精读：§2.2–2.3、表1、表3、附录D–F | 方法、实验、算法及消融 |
| [DINOv3](https://arxiv.org/abs/2508.10104) | 所读版本 arXiv 2025 | 大组，有代码 | 分类继续改善而密集特征退化；Gram anchoring | 精读：§4、图5–10、附录B训练设置 | 本次补读机制、训练设置；评测复用R001 |
| [Virchow2](https://arxiv.org/abs/2408.00738) | 所读版本 arXiv 2024 | 有详细配方消融及模型 | KoLeo→KDE、弱缩放裁剪、去solarization | 精读：§3–5、附表A5–A8 | 方法、实验、附录配置和消融 |
| [SINDER](https://arxiv.org/abs/2407.16826) | ECCV 2024 | oral，有代码 | 已有 DINOv2 的高范数缺陷修复 | 精读：§4–5、算法1、表3–7 | 方法、实验、官方README |
| [Vision Transformers Need Registers](https://arxiv.org/abs/2309.16588) | ICLR 2024 | 主会，有代码 | 解释并处理高范数伪影token | 精读：§2–3、表2、图8 | 正文方法与实验 |
| [Cluster and Predict Latent Patches／CAPI](https://arxiv.org/abs/2502.08769) | TMLR 2025 | 有代码及系统消融 | iBOT头分布错配、目标聚类解耦、位置坍缩 | 精读：§3–4、表1、附录G | 方法、实验、相关附录、官方README |
| [Split Invariant Equivariant Representations／SIE](https://proceedings.mlr.press/v202/garrido23b.html) | ICML 2023 | 主会，有代码 | 将“不变”与“保留变化信息”分开 | 精读：§4.2、表1、附录E表S4 | 方法、实验、颜色等变附录 |
| [On the Importance of Asymmetry for Siamese Representation Learning](https://openaccess.thecvf.com/content/CVPR2022/html/Wang_On_the_Importance_of_Asymmetry_for_Siamese_Representation_Learning_CVPR_2022_paper.html) | CVPR 2022 | 主会 | 弱teacher／强student的通用依据 | 精读：§4.3、§5、附录D | 正文及增强消融 |
| [Patch-Level Representation Learning／SelfPatch](https://openaccess.thecvf.com/content/CVPR2022/html/Yun_Patch-Level_Representation_Learning_for_Self-Supervised_Vision_Transformers_CVPR_2022_paper.html) | CVPR 2022 | oral，有代码 | 用相似邻域patch监督局部表征 | 精读：§3、表4–6 | 正文方法、实验与消融 |
| [VICRegL](https://arxiv.org/abs/2210.01571) | NeurIPS 2022 | 主会，有代码 | 结合空间对应和特征相似度的局部匹配 | 读方法和实验设置 | 方法、实验及表1–2 |
| [Why Prototypes Collapse](https://arxiv.org/abs/2510.20108) | ICLR 2026 | 主会，有代码入口 | 原型冗余与编码器—原型共同优化 | 精读：§2–4、表1、§5局限、附录A.3 | 方法、实验、局限 |
| [UNI](https://www.nature.com/articles/s41591-024-02857-3) | Nature Medicine 2024 | 有模型、详细评测 | DINOv2病理配方；局部裁剪较弱 | 精读：Online Methods、Extended Data表8 | 预印本方法、扩展表、期刊正文 |
| [Phikon-v2](https://arxiv.org/abs/2409.09173) | 所读版本 arXiv 2024 | 有模型及详细训练表 | 随机初始化DINOv2；长训和模型选择 | 精读：§3.2、Extended Table 5 | 方法、实验、配置表 |
| [Hibou](https://arxiv.org/abs/2406.05074) | 所读版本 arXiv 2024 | 有模型 | DINOv2＋registers＋RandStainNA | 读方法和实验设置 | §3–4及评测设置 |
| [RudolfV](https://arxiv.org/abs/2401.04079) | 所读版本 arXiv 2024 | 有具体领域续训设置 | 通用DINOv2初始化、跨切片颜色迁移 | 精读：Methods的Data augmentation和Training | 方法、实验、局限 |
| [Prov-GigaPath](https://www.nature.com/articles/s41586-024-07441-w) | Nature 2024 | 有代码及模型 | tile级DINOv2与slide级LongNet分开训练 | 读方法和实验设置 | 正文、预处理及预训练方法 |
| [DinoBloom](https://arxiv.org/abs/2404.05022) | MICCAI 2024 | 主会，有代码 | 本领域续训基线 | 精读：§2、表1及训练调度代码 | R001记录；本次补核原文与代码 |
| [RedDino](https://arxiv.org/abs/2508.08180) | MICCAI 2025 | 主会，有代码 | 去local crops、去KoLeo、改centering | 精读：§3.1、图2、表1–2 | R001记录；本次补核原文 |
| [Benchmarking SSL on Diverse Pathology Datasets](https://arxiv.org/abs/2212.04690) | CVPR 2023 | 主会，有代码 | 颜色增强的病理SSL消融 | 精读：增强消融及表7 | 复用R001全文卡片 |
| [Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11) | MICCAI 2021 | 主会 | OD基底混合；包含骨髓实例分割 | 精读：§2–3、目标域访问条件 | 复用R001全文卡片 |
| [RandStainNA](https://arxiv.org/abs/2206.12694) | MICCAI 2022 | 主会，有代码 | 用真实染色统计约束增强 | 读方法和实验设置 | 复用R001全文卡片 |
| [SADA](https://arxiv.org/abs/2412.02976) | 所读版本 arXiv 2024 | 有代码入口 | 血细胞染色基底处理与特征对齐 | 精读：§III–IV、表I–III | 复用R001预印本全文卡片 |

## 关键论文卡片

### 1. [TIPSv2](https://arxiv.org/abs/2604.12012) · CVPR 2026

- **做了什么**：在图文对比训练中加入 DINO 与 iBOT 类自监督目标。iBOT++ 将 patch监督从masked位置扩展到全部位置；Head-only EMA与多粒度文本是另外两项改动。
- **实验设置**：116M张WebLI图文数据；ViT-g预训练，再蒸馏小模型。完整训练为224分辨率90k步、batch 8192，再高分辨率9k步、batch 4096；主要消融统一224分辨率100k步。不是10万图的DINOv2领域续训。
- **作者报告的关键数字**：表4只加入iBOT++时，ADE150文本零样本分割mIoU由3.5到17.6，ImageNet k-NN由83.2到84.4；**VOC线性分割由82.8到82.5**。因此，不能概括为“单加iBOT++，所有分割指标都提升”。
- **作者说明的边界**：Head-only EMA依赖图文对比损失约束编码器；作者指出完全共享编码器和head会造成严重不稳定。附录将iBOT++迁移到CLIP，仍有文本监督。
- **代码**：[google-deepmind/tips](https://github.com/google-deepmind/tips)。已核到模型、推理和下游示例；未核到足以恢复全部预训练超参数的训练实现。
- **最相关部分**：§3.1–3.4、表3–4、附录A.1–A.2、A.9。

#### Q1：iBOT++究竟改了什么

用 \(m_i=1\) 表示masked位置，\(q_i\) 表示完整输入经过teacher及其投影头后得到的目标概率分布，\(p_i\) 表示masked输入经过student得到的预测概率分布。论文式(2)与式(3)分别是：

\[
\mathcal L_{\mathrm{iBOT}}
=-\sum_{i=1}^{N}m_i\,q_i^\top\log p_i ,
\]

\[
\mathcal L_{\mathrm{iBOT++}}
=-\sum_{i=1}^{N}q_i^\top\log p_i .
\]

核实结果：

1. **visible token的目标仍是同一空间位置的teacher原型分布**，不是RGB、类别标签、student自己的预测，也不是另造一个visible专用目标。
2. student仍接收masked输入；teacher接收对应的完整输入。增加的是visible位置上的直接监督，**不是取消masking**。
3. teacher目标停止梯度；student的预测头与编码器接受梯度。普通iBOT中visible token也可通过注意力间接收到梯度，不能说它们原先“完全不训练”。
4. 原文没有独立的visible loss系数。每个patch在式(3)中等权；在75%masking且使用相同reduction时，可写成
   \[
   \overline{\mathcal L}_{++}
   =0.75\,\overline{\mathcal L}_{M}
   +0.25\,\overline{\mathcal L}_{V}.
   \]
   这不同于把两组分别求均值后直接相加。
5. 附录A.9给出的总体配比是
   \[
   \mathcal L
   =\mathcal L_{\mathrm{CLIP}}
   +1.0\,\mathcal L_{\mathrm{DINO}}
   +2.0\,\mathcal L_{\mathrm{iBOT++}}.
   \]
   其中2.0是整个patch目标的权重，不是visible与masked的配比。
6. 使用EMA centering与sharpening。**不能把DINOv2的Sinkhorn目标构造称作TIPSv2原配方。**

作者在附表12报告：

| masking比例 | VOC线性分割mIoU | ADE150文本零样本分割mIoU |
|---|---:|---:|
| 0 | 78.8 | 1.0 |
| 0.5 | 82.5 | 2.4 |
| 0.75 | 82.6 | 13.6 |

这些结果支持作者在其图文预训练中保留75%masking，不能据此确定血细胞续训的最优比例。

#### 纯视觉DINOv2移植时，哪些已明确，哪些仍需定义

**可明确保留的机制**：masked student、完整teacher、teacher停止梯度、对应位置的原型交叉熵，并将监督位置扩展至visible patch。

**不属于这一处改动的内容**：Head-only EMA、文本分支、双CLS文本设计、多粒度caption、改优化器和改masking比例。原文没有证明去掉CLIP后仍可安全使用Head-only EMA。

还存在三项实现歧义，不能伪装成已经完全复现：

- 原文公式写的是求和，所核公开材料不足以确认实现中的完整reduction与缩放。
- DINOv2默认有`mask_sample_probability: 0.5`。论文没有说明移植时应只扩展被mask视图，还是连未mask视图也计算全部patch损失。
- DINOv2原代码只将选中masked token送入patch head及Sinkhorn。扩展到全部token后，必须同步处理索引、token计数、`masks_weight`和目标归一化；只删loss中的mask乘子并不完整。

因此，“在固定DINOv2配方下扩展patch监督范围”可以定义清楚，但应记为**受iBOT++启发的纯视觉迁移**，不能称为原文已验证的纯视觉复现。

**计算开销**：编码器未必需要额外前向，但patch head处理量会增加。静态计算：224输入、patch14有256个patch；若原型数为65536，每图单个全patch logits张量有16,777,216个元素，FP16约32 MiB，尚未计入其他张量和反向。它不是几乎零显存成本的改动。

### 2. [Near, far：NeCo](https://arxiv.org/abs/2408.11054) · ICLR 2025

- **做了什么**：对预训练骨干进行dense post-pretraining。利用裁剪坐标将两个视图的重叠区域ROI Align，再要求对应patch相对于一组参考patch的近邻排序一致。
- **核心机制**：
  \[
  D_s(i,j)=1-\cos(F_s^i,F_r^j),\quad
  D_t(i,j)=1-\cos(F_t^i,F_r^j).
  \]
  可微排序产生 \(Q_i^s,Q_i^t\)，然后优化
  \[
  \mathcal L_{\mathrm{NeCo}}
  =-\sum_{i,j,k}Q_i^t(j,k)\log Q_i^s(j,k).
  \]
  匹配的是相对邻域结构，不是K维语义原型，也不是只拉近一个最近邻。
- **实验设置**：主要使用约118k张COCO训练图，骨干包括DINOv2-S/B及带register版本。附录给出DINOv2骨干学习率\(10^{-6}\)、新投影头\(10^{-4}\)，teacher EMA从0.9995到1，ROI对齐到7×7；消融覆盖batch 1–64。常规骨干后训练25轮；**DINOv2最佳高分辨率配置的附表7注明约第7轮后停止，约18.8 GPU小时**。224/98配置用于消融，不能与518/98最佳配置混写。
- **作者报告的关键数字**：表2，DINOv2R-S/14→NeCo，VOC冻结线性分割79.0→81.5，ADE20K 40.0→40.7；B/14对应为80.2→84.4、43.0→46.5。附表16中加入ROI Align，VOC线性分割75.8→78.9。
- **作者自己的局限/失败案例**：可把不同物体的相似部件互相匹配；小物体和裁剪会改变局部语义。主体实证集中在密集任务，**不能据此认定CLS分类一定保持**。
- **代码**：[vpariza/NeCo](https://github.com/vpariza/NeCo)。
- **最相关部分**：§3–4、表2、附录A.1、表7、表16、附录C。

**适用性与成本**：已有直接续训DINOv2的证据，无需文本或人工分割标签；成本包括ROI Align、patch距离与可微排序，排序矩阵随参考patch数量增长。作者的A6000耗时不能直接换算成3090耗时；224配置也不等于最佳配置。该方法处理对应关系，但不保证裁剪区域一定含细胞前景。

### 3. [Simplifying DINO via Coding Rate Regularization](https://arxiv.org/abs/2502.10385) · ICML 2025

- **做了什么**：用归一化特征之间的欧氏距离进行student–teacher对齐，以显式coding-rate项防止坍缩；移除DINO/iBOT大原型头、softmax、centering及KoLeo等组件。
- **核心损失**：
  \[
  d(x,y)=\tfrac12\|x-y\|_2^2,\qquad
  R_\varepsilon(\Gamma)
  =\tfrac12\log\det(I+d\Gamma/\varepsilon^2).
  \]
  SimDINO优化跨视图CLS对齐减去
  \(\gamma R_\varepsilon(\operatorname{Cov}(z_s^{CLS}))\)；
  SimDINOv2再加入masked patch的teacher–student距离项，见式(17)。teacher仍使用EMA。
- **实验设置**：主要在ImageNet-1K同预算预训练100轮，使用两个224全局视图及十个96局部视图；另有COCO小数据实验。评估ImageNet k-NN/linear、ADE20K冻结线性分割、DAVIS和COCO。**主要证据是重新预训练，不是从官方DINOv2权重领域续训。**
- **作者报告的关键数字**：ViT-B/16、100轮，DINOv2→SimDINOv2的ImageNet k-NN为76.0→78.1，linear为77.2→79.7；ADE20K冻结线性mIoU为32.5→36.9。ViT-L对应提升更小。
- **作者自己的局限**：\(\gamma\)的尺度推导仍含需调节的常数；论文没有给出DINOv2-S血细胞续训专用值。去掉EMA后，SimDINO仍能训练，但k-NN下降明显，不能把“可不坍缩”写成“无需EMA也同样好”。
- **代码**：[RobinWu218/SimDINO](https://github.com/RobinWu218/SimDINO)。
- **最相关部分**：§2.2–2.3、表1与表3、附录D算法、附录E配置、附录F消融。

**适用性与成本**：可保留ViT骨干，但它同时替换多个目标组件，不能称为“只修改KoLeo”的消融。静态复杂度上，协方差构造涉及\(Bd^2\)，直接logdet分解涉及\(d^3\)；同时省去大K原型头。4×3090上的净显存、吞吐和收敛时间没有本文直接证据。

### 4. [DINOv3](https://arxiv.org/abs/2508.10104) · 所读版本 arXiv 2025

- **做了什么**：记录长训中全局分类改善、密集特征变差的现象，并用Gram anchoring约束patch间关系。
- **核心公式**：对每个patch做L2归一化，令\(X_s,X_g\in\mathbb R^{P\times d}\)：
  \[
  \mathcal L_{\mathrm{Gram}}
  =\|X_sX_s^\top-X_gX_g^\top\|_F^2.
  \]
  这里比较的是**patch×patch的关系矩阵**。Gram teacher来自早期空间表征较好的检查点，与常规EMA teacher不是同一个角色。
- **实验设置**：论文在大模型长训后加入refinement，保留DINO、iBOT等目标。Gram仅用于global crops；高分辨率变体让Gram teacher处理更高分辨率后下采样。原配方更新Gram teacher的周期为10k步，附录报告权重2。
- **作者报告的关键结果**：§4显示分类与分割走势分离；加入Gram后，密集任务在首个10k步内明显改善。R001已记录其最终模型评测，本次不把最终模型分数当成Gram单项增益。
- **作者说明的边界**：这种局部一致性退化与register解决的高范数异常不同；使用register后仍会发生。不能仅凭血细胞分类强、分割弱就断言病因相同。
- **代码**：[facebookresearch/dinov3](https://github.com/facebookresearch/dinov3)。
- **最相关部分**：§4、式(2)–(3)、图5–10、附录B训练设置。

**适用性与成本**：关系损失不要求两个骨干输出相同特征坐标，因此比逐特征锁定更宽松。需要额外Gram teacher前向；关系矩阵计算量约\(P^2d\)、存储约\(P^2\)。将官方DINOv2初始化权重当作整个领域续训的固定anchor，是可描述的迁移方案，**不是原文已验证设置**；原文权重2也不能脱离reduction直接照搬。

### 5. [Virchow2](https://arxiv.org/abs/2408.00738) · 所读版本 arXiv 2024

- **做了什么**：针对组织重复、细胞形态和颜色分布修改DINOv2：KoLeo改为KDE；随机裁剪缩放改为extended-context translation，简称ECT；比较保留或去除solarization。
- **核心公式**：
  \[
  H_{\mathrm{KDE}}
  =-\frac1n\sum_i\log\sum_j
  \exp(\kappa z_i^\top z_j),\qquad \kappa=5.
  \]
  包含自身比较，以获得有界的近距离梯度；训练中最大化该熵估计。KoLeo的最近邻对数距离在两样本极接近时有不同的梯度行为。
- **实验设置**：配方消融使用ViT-B/16、batch 1024、约112k步，学习率\(2\times10^{-4}\)，global/local为224/96。ECT从392×392原区域抽取视图，使用较弱尺度及长宽比变化。正式模型的数据量和模型规模远大于本轮。
- **作者报告的关键数字**：附表A6，OOD平均加权F1，标准DINOv2为82.5，单加KDE为83.4，单加ECT为82.1，ECT＋KDE为84.4。**ECT单独并非所有任务都提升**；文中小数差与箭头差值存在舍入影响。
- **作者自己的局限**：增强收益依赖任务，弱缩放可能减少尺度不变性；正式模型利用多倍率数据弥补。大模型稳定性还涉及温度、优化器及归一化，不能全部归因于KDE。
- **代码**：[官方模型入口](https://huggingface.co/paige-ai/Virchow2)；本次未完成训练实现逐项核对。
- **最相关部分**：§3.1–3.2、§5.2、附表A5–A8。

**适用性与成本**：KDE替换具有明确公式，主要是batch内两两相似度，约\(B^2d\)。ECT依赖比输出视图更大的原始视野；不能对已经紧裁的单细胞图假定仍有相同上下文。

### 6. [SINDER](https://arxiv.org/abs/2407.16826) · ECCV 2024 oral

- **做了什么**：将高范数缺陷与网络线性化后的主奇异方向联系起来，用少量无标签图修复已有模型。它不是普通全参数DINO续训。
- **核心机制**：以归一化token在缺陷方向上的投影识别异常token；目标来自3×3邻域的加权平均。权重同时考虑邻居的缺陷程度和空间距离，再最小化异常token到目标的距离。
- **实验设置**：主要修复DINOv2-giant。使用ImageNet训练集随机30k图、一轮，输入518，batch 1，SGD学习率0.005、momentum 0.9、weight decay 0；作者报告约6小时/V100。按算法1限制更新层数，并主要学习部分线性层的奇异值，排除Q/K等参数。
- **作者报告的关键数字**：表3，ImageNet linear top-1为86.53→86.29，k-NN为83.53→83.51；表4/6，ADE20K线性mIoU为48.83→51.11。
- **作者自己的失败案例**：放宽为学习更多奇异值及bias时，分类可严重坍缩；表6最宽松设置的k-NN仅6.64。限制参数自由度是方法核心。
- **代码**：[haoqiwang/sinder](https://github.com/haoqiwang/sinder)。
- **最相关部分**：§4、算法1、§5、表3–7。

**适用性**：原文确实修复现有检查点；但主要证据来自giant。尚不能认定DINOv2-S、DinoBloom-S存在同样程度的奇异缺陷，也不能用“加一个平滑loss、全参数续训”冒充SINDER。

### 7. [Vision Transformers Need Registers](https://arxiv.org/abs/2309.16588) · ICLR 2024

- **做了什么**：观察到部分patch被用于存储全局信息，产生高范数异常；加入额外可学习register token，提供独立的信息存储位置。
- **实验设置**：在DeiT-III、OpenCLIP和DINOv2训练中加入register。DINOv2实验使用ImageNet-22k上的ViT-L，比较0、1、2、4、8、16个register；主要使用4个。
- **作者报告的关键数字**：表2，DINOv2加入register后，ImageNet linear 84.3→84.8，ADE20K mIoU 46.6→47.9，NYUd RMSE 0.378→0.366。
- **作者说明的边界**：这是训练中加入token的结果，不能当作向任意已发布权重临时插入随机register就能立即复现收益的证据。
- **代码**：[facebookresearch/dinov2](https://github.com/facebookresearch/dinov2)。
- **最相关部分**：§2–3、表2、图8。

**成本与续训适用性**：多几个token增加注意力计算，改动规模较小；但原文没有验证本轮这种无register骨干、10万血细胞图、短时间续训协议。它也不替代Gram anchoring所处理的局部一致性问题。

### 8. [Cluster and Predict Latent Patches：CAPI](https://arxiv.org/abs/2502.08769) · TMLR 2025

- **做了什么**：指出iBOT student head接收masked预测token、teacher head接收真实patch token，两侧输入分布不同。将teacher目标的在线聚类与student的MIM训练解耦，并使用分离的cross-attention预测器。
- **核心机制**：teacher特征归一化后与可学习centroid计算分配；Sinkhorn生成均衡目标，聚类参数使用独立目标和优化器学习。student预测聚类分配。另按空间位置分别做Sinkhorn，抑制只预测位置的捷径。
- **实验设置**：ViT-L；ImageNet-22k上100k步消融，另在多个大数据集训练。含独立预测器、register、masking策略等配套变化，不是原DINOv2上的单项替换。
- **作者报告的关键数字**：表1(c)，无全局DINO损失的所比较设置中，MLP＋iBOT的ImageNet attentive probe为11.1；MLP＋CAPI为80.8，linear聚类head＋CAPI为81.4。该表的ADE20K是patch k-NN分割，**不能写成常规线性分割**。
- **作者自己的边界**：它没有训练一个CLS全局表示，分类主要使用attentive probe；不能直接拿该成绩与CLS linear比较。主要完整设置仍是大规模从头训练。
- **代码**：[facebookresearch/capi](https://github.com/facebookresearch/capi)。
- **最相关部分**：§3.1–3.2、表1、§4.1、附录G–H。

**适用性与成本**：证明“teacher目标构造”和“位置捷径”是可单独研究的机制；完整复现还需增加预测器及聚类训练，改动范围大于iBOT++。论文没有证明其中某一组件直接用于短期血细胞续训即可获得完整收益。

### 9. [Split Invariant Equivariant Representations：SIE](https://proceedings.mlr.press/v202/garrido23b.html) · ICML 2023

- **做了什么**：把表示拆成不变与等变两部分；前者跨增强对齐，后者通过由变换参数驱动的预测器对齐。预测器权重由hypernetwork产生，减少模型忽略变换参数的机会。
- **核心机制**：
  \[
  z_{\rm inv}(t_gx)\approx z_{\rm inv}(x),\qquad
  z_{\rm equi}(t_gx)\approx p_g(z_{\rm equi}(x)).
  \]
  原方法还包含防坍缩正则；只有这两个对齐关系并不构成完整损失。
- **实验设置**：合成3D物体、姿态与颜色变化；主要ResNet-18，2000轮。评估类别、旋转及颜色预测；不是病理或血细胞DINOv2。
- **作者报告的关键数字**：附录E表S4，对旋转和场景颜色共同学习等变后，SIE颜色预测\(R^2=0.98\)；但分类80.93，低于表中VICReg的84.74。保留变化信息有实证，**分类无损没有实证保证**。
- **作者说明的局限**：需要知道变换参数；普通预测器可能忽略参数，退化为不变学习。合成场景的颜色参数不能直接等同医学染色因素。
- **代码**：[facebookresearch/SIE](https://github.com/facebookresearch/SIE)。
- **最相关部分**：§4.2、表1、附录D–E。

**适用性**：可借鉴“不要让所有表示都对所有颜色变化不变”的结构原则；没有证据证明它能区分医院偏色与嗜酸/嗜碱诊断色彩。经验OD基底变换也不能未经核实就当成满足原等变假设的群作用。

### 10. [Patch-Level Representation Learning：SelfPatch](https://openaccess.thecvf.com/content/CVPR2022/html/Yun_Patch-Level_Representation_Learning_for_Self-Supervised_Vision_Transformers_CVPR_2022_paper.html) · CVPR 2022 oral

- **做了什么**：从patch的空间邻域中选择特征相似的patch作为正样本，经聚合后提供teacher目标；与全局SSL目标共同训练。
- **核心机制**：默认3×3邻域内选择top-4相似patch：
  \[
  \mathcal L_{\rm total}
  =\mathcal L_{\rm SSL}
  +\lambda\mathcal L_{\rm SelfPatch},
  \]
  patch目标使用teacher聚合结果并停止梯度。
- **实验设置**：COCO预训练，比较DINO/MoBY、ViT及Swin；评估ADE20K、DAVIS等。默认\(\lambda=0.1\)，附表比较邻域、top-k、聚合与损失权重。
- **作者报告的关键数字**：表5–6，DINO ViT-Ti/16的DAVIS \((J\&F)_m\)由55.1到57.0；top-4优于该消融中的top-1和top-8。去除聚合模块的对应设置为51.4。
- **作者自己的边界**：邻居并非全部属于相同语义，不能把所有邻域patch无条件视为正样本。
- **代码**：[官方论文页](https://openaccess.thecvf.com/content/CVPR2022/html/Yun_Patch-Level_Representation_Learning_for_Self-Supervised_Vision_Transformers_CVPR_2022_paper.html)提供代码入口；本次未审训练实现。
- **最相关部分**：§3、表4–6。

**适用性与成本**：提供不依赖“小裁框整体等于整图语义”的局部监督；增加邻域选择、teacher聚合和patch head。论文验证的是DINO等设置，不能直接称为DINOv2-S领域续训已验证模块。

## Q2–Q3：两项机制候选与证据边界

按“有顶会机制实证、可保留ViT骨干”收束为以下两项，供执笔方比较：

| 候选 | 已有直接证据 | 与本轮吻合的部分 | 仍缺什么 |
|---|---|---|---|
| **NeCo：patch近邻排序一致性** | ICLR 2025；对已有DINOv2后训练；约118k张COCO图 | 数据量接近；无需标签或文本；直接修改密集学习机制 | 主要最佳配置518分辨率；没有本轮血细胞分类保持证据；没有3090吞吐 |
| **SimDINOv2：显式coding-rate防坍缩＋特征对齐** | ICML 2025；同预算分类与分割对照；有理论尺度分析 | 直接改原型交叉熵、centering及防坍缩机制；无需额外数据 | 主证据来自重新预训练；从官方DINOv2-S短续训的稳定性和预算未验证 |

此外，Gram anchoring有明确的密集特征保持依据；KDE有病理配方消融；SINDER与register分别有针对高范数缺陷的证据。这些机制处理的现象不能混为一谈。

关于“linear输给k-NN”：

- 本次没有找到能直接解释R002所述血细胞现象的因果证据。原型冗余、各向异性、空间退化与跨域线性头失效是不同问题。
- [Why Prototypes Collapse](https://arxiv.org/abs/2510.20108)将原型冗余追溯到编码器与原型的共同优化，并用独立online GMM/EM更新原型。其主要方法实验以CARP为中心，不能直接写成“已修复DINOv2领域续训”。
- 该文明确承认：**消除原型坍缩并不总能改善下游迁移**；GMM增加超参数，且原型更新未必跟得上编码器变化。因此，原型更分散本身不能证明跨域分类会更好。
- k-NN与linear对支持集、距离归一化、线性头训练域及正则不同敏感；没有对齐这些协议，不能仅用二者差距诊断特征几何。

## Q4：保留局部收益、减少错误局部正样本的做法

| 做法 | 原文机制与消融 | 能解决到哪一步 |
|---|---|---|
| **坐标对齐后再施加局部约束** | NeCo按裁剪坐标ROI Align，要求两视图至少有原图1%的交集；附表16给出对齐消融 | 确认比较的是对应区域；不保证该区域含细胞前景 |
| **邻域内选相似patch** | SelfPatch在3×3邻域选top-4，再聚合teacher目标；表4–6 | 减少“所有邻居都是正样本”的错误假设；仍会受当前特征错误影响 |
| **空间关系与特征距离双匹配** | [VICRegL](https://arxiv.org/abs/2210.01571) §3结合已知几何位置及特征近邻，对局部表示施加VICReg目标 | 不必把一个小crop的全局表示直接拉成整图表示；主要证据来自ResNet/ConvNeXt |
| **较弱的局部缩放范围** | UNI使用global面积范围0.48–1.0、local 0.16–0.48；保留8个local crops | 是领域配方实例；没有证明任意单细胞图都不会切到背景 |
| **扩大源视野、少缩放多平移** | Virchow2 ECT，392源区域→224/98视图；与KDE有组合消融 | 保留形态与上下文；需要更大原始视野，不适用于凭空扩展紧裁单细胞 |

VICRegL表1也体现取舍：ResNet-50下，VICReg分类71.5、VOC冻结分割47.8；VICRegL \(\alpha=0.9\)为71.2和54.0。局部收益不自动意味着分类严格不降。

**未查到能够保证血细胞local crop一定保留有效诊断区域的通用方案。** 上述工作提供的是对应约束、邻域选择或弱裁剪依据，不能写成已经解决“纯背景假正样本”。

## Q5：“忽略医院偏色，但不变成色盲”的证据

| 路径 | 已有证据 | 不能扩大成什么 |
|---|---|---|
| **原图/弱扰动teacher，强扰动student** | [Asymmetry](https://openaccess.thecvf.com/content/CVPR2022/html/Wang_On_the_Importance_of_Asymmetry_for_Siamese_Representation_Learning_CVPR_2022_paper.html) §4.3：弱增强只放target，ImageNet linear 65.8→67.2；只放source降至51.0 | 未验证OD迁移，更没有证明保留嗜酸/嗜碱色彩 |
| **表示拆分为不变与等变部分** | SIE对颜色参数保留有量化实证，附表S4颜色预测\(R^2=0.98\) | 不能把“能预测增强颜色”当作“能识别诊断色彩”；存在分类代价 |
| **同结构、不同染色统计的视图** | RudolfV在DINOv2视图生成中，从同batch另一patch所对应切片采样颜色统计并迁移；还保留标准颜色增强 | 没有单项证明内部相对染色差被完整保留 |
| **OD基底混合、限制扰动范围** | Stain Mix-Up/SADA提供基底与浓度处理；RandStainNA提供统计分布约束，详R001 | 对H&E或特定血细胞设置有效，不证明任意rank-2分解和任意混合都保持诊断语义 |
| **保留原色信息的旁路/视图** | 与不变—等变拆分原则相容 | 本次未找到直接验证“原色视图＋OD供体混合＋DINOv2续训”完整组合的论文 |

需要保留的两条原文事实：

- Kang等CVPR 2023的病理SSL消融报告强ColorJitter可能有害，但RandomGrayscale有帮助；不能统一写成“灰度化一定破坏医学SSL”。
- 将两视图拉近，只说明模型被要求对该变换不敏感。**变换是否只改变医院因素，仍取决于变换本身**。rank-2经验OD分解不能自动获得“医院基底”和“诊断浓度”的可辨识性。

本次没有查到在公开血细胞数据上，同时验证跨医院不变性、嗜酸/嗜碱信息保留及密集任务收益的直接工作。

## Q6：领域预训练与续训配方

### 已核到的实践

| 工作 | 初始化/训练性质 | 主要配方与预算 | 对本轮能提供的依据 |
|---|---|---|---|
| **DinoBloom** | 通用DINOv2权重继续训练 | 224；去global-local loss；S的总batch为1216；作者报告4k–8k步附近峰值；8×A100 | 最接近本领域；但原数据规模、batch和当前配置调度不同 |
| **RedDino** | 基于DINOv2领域训练 | 约125万patch；去local、去KoLeo、用Sinkhorn；S batch512，2000步；2×A100 80GB | RBC领域的短训练实例；没有定量分割提升实证 |
| **RudolfV** | 明确用LVD-142M预训练的DINOv2初始化student | ViT-L/14；batch960；625k步；LR \(2\times10^{-4}\)→0；100k warmup；颜色统计跨切片迁移 | 可核到的通用→病理续训实例，但不是小数据短训 |
| **UNI** | DINOv2大规模病理预训练；所读段未明确骨干初始化来源 | 约100M patches；125k步，batch3072；末12.5k高分辨率；较弱crop；使用默认配置中共享head、EMA centering | 说明“使用DINOv2”不等于完整复制其论文配方 |
| **Virchow** | 所读[预印本](https://arxiv.org/abs/2309.07778)为大规模病理预训练 | ViT-H；更长LR及teacher温度warmup；拼接CLS与patch均值用于部分下游 | 不是10万图短续训范例 |
| **Virchow2** | 大规模预训练及小模型蒸馏 | KDE、ECT、多倍率；大模型另改优化器、归一化及teacher温度 | 有独立配方消融，不能把整套收益归给单一组件 |
| **Phikon-v2** | 明确随机初始化ViT-L | 计划250k步，batch4096，base LR \(4\times10^{-3}\)；LR warmup25k、teacher温度warmup75k；发布100k步检查点 | 是从头训练，不能用作DINOv2续训head初始化依据 |
| **Hibou** | 明确随机初始化 | DINOv2＋register；RandStainNA＋ColorJitter；不solarize；B为500k步、L为1.175M步，batch1024 | 提供领域增强实例，不是短期续训 |
| **Prov-GigaPath** | tile编码器使用DINOv2；另训slide编码器 | tile阶段base LR \(4\times10^{-3}\)、总batch384；LongNet/MAE是另一阶段 | 不能把slide阶段30轮、两天的预算当作tile-DINOv2预算 |

### 当前DinoBloom代码不能直接等同论文最佳检查点

本次核对了官方`custom.yaml`、`train.py`、`ssl_meta_arch.py`及DINOv2默认配置。

| 项目 | 当前代码静态结果 |
|---|---|
| 总调度 | `epochs: 200` × `OFFICIAL_EPOCH_LENGTH: 500`＝100k步 |
| LR warmup | `warmup_epochs: 20`＝10k步 |
| base LR | \(2\times10^{-4}\)，按总batch的平方根缩放 |
| teacher EMA起点 | 0.994 |
| heads | `ibot.separate_head: true` |
| local crops | 配置为1；局部DINO loss只在`n_local_crops > 1`时累计 |
| 全局DINO分母 | 仍包含`max(n_local_crops * 2, 1)`，因此local=1与local=0不等价 |

论文的4k–8k是作者报告的性能峰值区间，**不是当前配置总调度只有4k–8k步**。直接截短运行而保留10k warmup，会改变整个有效学习率轨迹。

### DINO/iBOT head初始化

[官方DINOv2训练代码](https://github.com/facebookresearch/dinov2/blob/main/dinov2/train/ssl_meta_arch.py)与当前DinoBloom代码中：

- 骨干权重加载与SSL head构造是不同步骤。普通公开骨干权重不能自动提供匹配的DINO/iBOT训练head。
- head新建后，`prepare_for_distributed_training`将student各子模块复制给teacher，随后teacher关闭梯度。
- 若加载的是完整SSL checkpoint，应明确恢复了哪些head、center、优化器和调度状态；这与“只加载骨干，再新建head”是不同初始化。
- 多数医学论文没有完整披露这些细节。不能从“使用DINOv2初始化”推出其历史head一定继承或一定随机。

### 10万图上的步数、batch与公平口径

**没有查到可直接抄用的统一“小数据DINOv2-S续训标准”。** 已有论文的步数必须连同数据量和总batch一起理解。

对10万图，按抽样次数换算：

\[
\text{等效遍历次数}
=\frac{\text{更新步数}\times\text{总batch}}{100000}.
\]

| 更新步数 | 总batch256 | 总batch512 |
|---|---:|---:|
| 2000 | 5.12次 | 10.24次 |
| 4000 | 10.24次 | 20.48次 |
| 8000 | 20.48次 | 40.96次 |

这是静态换算，不是建议训练时长，也不表示每张图都均匀出现。

可从已核文献和代码确定的公平口径是：共同记录初始化、抽样次数、global/local视图、masking、head共享方式、损失reduction、实际学习率和EMA轨迹、模型选择规则及计算开销。梯度累积增加有效优化batch，**不会自动把每个microbatch的Sinkhorn或KoLeo统计变成大batch统计**。

防止密集先验被洗坏的现有证据主要来自：

- NeCo：预训练骨干使用远低于新head的学习率。
- SINDER：限制可学习参数，避免大范围改变表示。
- DINOv3：用独立Gram teacher约束patch关系。

它们没有给出一组已验证适用于本轮的统一参数，也没有证明R002所述现象必然由“续训洗坏空间先验”造成。

## Gemini已知的核实

- **DinoBloom：✓存在，主要记忆正确。** 关闭的是global-local loss；当前代码仍产生一个local view，且其数量影响全局loss分母。4k–8k为论文报告的峰值区间，不能替代完整调度。
- **RedDino：✓存在。** 原文确认去local、去KoLeo、改Sinkhorn、patch优于单细胞及2000步训练。作者对KoLeo为何有害的解释是其RBC设置下的讨论，不是所有血细胞的定理；未报告定量分割基准。
- **DINOv3：✓存在，Gram anchoring记忆正确。** 约束patch关系；与高范数异常不同，不能用register替代。
- **TIPSv2：✓存在，visible token加入iBOT监督的记忆正确。** 官方仓库注明CVPR 2026。Head-only EMA依赖文本对比监督；未找到纯视觉DINOv2-S领域续训消融。
- **Stain Mix-Up：✓复用R001。** OD基底混合记忆基本正确；目标域染色矩阵访问条件须保留。
- **RandStainNA：✓复用R001。** 是统计约束增强，不是诊断性色彩必然保持的证明。
- **SADA：✓复用R001。** 包含染色处理和特征对齐，不是DINOv2自监督续训方法。
- **Kang等CVPR 2023：✓复用R001。** 强ColorJitter与RandomGrayscale的消融方向不同，不能一概删除颜色增强。
- **Registers：✓存在。** 训练中加入register改善特征；原文不等于对任意现成权重插token即可复现。
- **SINDER：✓存在，ECCV 2024 oral已核。** 适用于已有模型修复，但核心是受约束的奇异值更新，主要实验为giant。

## 跨领域

- **排序学习 → 局部SSL**：NeCo将可微排序用于patch邻域一致性，保留比“拉近/推远”更细的关系。
- **率失真与协方差体积 → 防坍缩**：SimDINO用logdet显式维持表示分散；不等于对语义类别作均衡假设。
- **群作用与系统辨识 → 保留变化信息**：SIE学习由变换参数驱动的表示变化，提供不变性之外的选择；医学变换是否满足相应假设仍需核实。
- **在线混合模型 → 原型学习**：CAPI和Why Prototypes Collapse将目标构造与编码器训练解耦；原型更多样并不保证迁移更好。
- **关系蒸馏 → 防遗忘**：Gram anchoring保持patch相似关系，允许特征坐标移动；比逐维特征固定施加不同约束。

## 同行的实验常规

- **划分**：医学外测通常强调病例隔离与外部队列；RudolfV、Phikon-v2提供具体实例。自然图像SSL则常在无标签训练集预训练，再按官方下游划分评测。使用无标签目标域也属于目标域访问，须明写。
- **指标**：分类同时看k-NN与linear，如SimDINO、SINDER；密集任务分开报告冻结线性、k-NN/聚类和全量微调，如NeCo、CAPI。聚类后的Hungarian匹配成绩不能直接称为无需标签定义的零样本分割。
- **机制消融**：TIPSv2表4固定步数和分辨率逐项累加；Virchow2附表A5–A8比较单项与组合；SelfPatch表4–6核对邻域和损失权重。组合收益不能归给其中一项。
- **种子与模型选择**：多篇工作未明确多次独立预训练；Phikon-v2的多次ABMIL训练、bootstrap和交叉验证不等于重复预训练。超参数或检查点应由训练/验证信息选择。
- **预算**：同时报告步数、batch、分辨率与硬件。NeCo的224消融和518最佳设置、GigaPath的tile和slide阶段，均不能混用。

## 用过的检索词

- 本地：`DINO`、`stain`、`TIPS`。
- 本领域：`DINOv2 pathology continued pretraining`、`Virchow2`、`Phikon-v2`、`Hibou`、`RudolfV`、`stain invariant self supervised`、`stain color equivariant`。
- 同一现象：`DINOv2 dense representation degradation`、`Gram anchoring`、`SINDER`、`register tokens`、`patch neighbor consistency`、`local crops background`。
- 核心目标：`Simplifying DINO Coding Rate Regularization`、`Cluster Predict Latent Patches`、`Why Prototypes Collapse`、`DINO von Mises Fisher`、`k-NN linear probe gap`。
- 跨领域：`Split Invariant Equivariant representations`、`asymmetric augmentation teacher student`、`VICRegL`、`SelfPatch`、`foreground self-supervised`、`object-aware self-supervised`。
- 精确核实：TIPSv2、NeCo、SimDINO、SINDER、SIE、Asymmetry等完整题名，以及arXiv原文、会议页和官方仓库。

## 没查清的

1. **TIPSv2完整训练实现中的reduction、全部温度和EMA超参数**，以及DINOv2的mask-sampling机制如何原样映射；现有公开材料不足以声称无歧义复现。
2. **iBOT++在纯视觉、小数据、领域续训中的收益**；Head-only EMA也缺少相应证据。
3. **能证明血细胞诊断性色彩被保留的颜色SSL消融**；SIE与病理染色增强均不能替代这一证据。
4. **DinoBloom历史最佳权重对应的固定配置、head初始化及训练日志**；当前仓库配置与论文峰值步数不能自动对应。
5. **NeCo、SimDINOv2、Gram迁移在4×3090上的实际吞吐、峰值显存和过夜收敛情况**；本次未运行实验。
6. 部分`lab lit`请求无返回或返回弱相关题目，通用搜索也有访问限制。已用原文、官方会议页和仓库补核所列论文；接口空结果没有作为“不存在”的依据。

## 召回检查（lab 自动对照，Codex 事先看不到清单）

- 召回检查：Gemini 预先列的 3 篇里搜到 1 篇；没搜到：Near, far: Patch-ordering enhances vision foundation models' scene understanding；DINO as a von Mises-Fisher mixture model（可能检索词偏了，也可能题目本来就记错了）
