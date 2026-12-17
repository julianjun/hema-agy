---
round: R001
author: codex
model: gpt-6.3-astra
via: lab ask 20261217-110104-codex-review-R001
at: 2026-12-17 11:30
plan_version: 1
---
# R001 审稿

## 值得做的地方

**四张卡的主体实验都可以保留，但执行前要修正数据隔离、少样本评估和预训练来源这三个问题。**

- E1 和 E2 的分工合理。真实跨库实验回答实际迁移时会发生什么，同图合成实验进一步隔离颜色变化，两者可以互相检验。
- E3 把 ColorJitter、灰度化、Solarize 拆开测，这一点有直接文献依据。Kang 等人的实验确实发现强颜色抖动有害，而灰度化有帮助。
- E4 将不同分割目标分组，并保留逐样本预测。尤其是把 BBBC041Seg 的混合血细胞前景单列，避免了把红细胞当成白细胞分割错误。

## 逐卡核实

下文论文数字均为作者报告，未在本地复现。本次通过 GitHub 联网核对了官方代码、作者项目页和 HemaRAI 论文实验部分。当前环境无法直连 arXiv、OpenAlex 和 Semantic Scholar，其他论文通过服务器保存的原文 PDF、正文和附录复核。数据量重新统计了本地清单，并直接检查了相关原始压缩包、划分表和异常图像。

### 数据集分工与预训练池

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| 全轮 | DinoBloom 汇总 13 个队列，Acevedo 不参加预训练 | ✓ 原文明确如此。BMC 和 AML-Hehr 使用 80/20 划分，后者明确按患者划分 | [DinoBloom](https://arxiv.org/abs/2404.05022) 图 1、第 2 节、第 5 页 |
| 全轮 | LA 对应后续公开的 MLL23 | ✓ MLL23 发布论文明确列 DinoBloom 为先前使用者。发布前有 41,906 张，去重后 41,621 张 | [MLL23](https://doi.org/10.1038/s41597-025-06223-x) 首节、Methods、参考文献 16 |
| 全轮 | 已对齐原论文的 12 个预训练来源 | ✗ 表中实际有 **13 个数据集**。缺 Chula，增加 Raabin Leukemia 和 KRD-WBC，最后一行把 LISC 和 Aslan 合在了一起 | DinoBloom 图 1、第 2 节；[当前官方资源表](https://github.com/marrlab/DinoBloom)；方案预训练表 |
| 全轮 | 预训练总量 100,033 张 | ✓ 各行建议抽样量相加正确。这是抽样计划数，尚未扣除所有重复、坏图及后续验证集 | 逐行重新求和 |
| E4 | BMC 171,374 张，21 类，训练 137,093、验证 17,146、测试 17,135 | ✓ 数量正确。属于第三方 HF 发布划分，与 DinoBloom 原论文的 80/20 不同 | 本地 `bmc/raw/huggingface/README.md`、`runs/_dedup/bmc/pixels.tsv` |
| E4 | BMC 剔除一组跨划分重复即可 | ✗ 另有一张严格解码失败的训练图。重复组本身还存在标签冲突 | 本次直接读取 Parquet，PIL 严格解码报 `broken data stream when reading image file`，具体记录见后文 |
| 全轮 | AML-Hehr 189 人、81,214 张，按患者划分 | ✓ 本地重新统计一致。另有一组完全相同的像素来自两个不同患者目录，单靠患者划分仍无法保证隔离 | `runs/_dedup/aml-hehr/{pixels.tsv,exact.json}`；[TCIA](https://www.cancerimagingarchive.net/collection/aml-cytomorphology_mll_helmholtz/) |
| E1、E4 | AML-Matek 18,365 张、15 类，MLL23 41,621 张、18 类 | ✓ 总量正确。20% 留出数是自行划分的目标数，尚无固定名单 | 本地两库 `pixels.tsv`；[AML-Matek 原文](https://doi.org/10.1038/s42256-019-0101-9) |
| 全轮 | NuClick 去重后训练约 1,213 张 | ✓ 原包训练图 1,220 张，掩膜 1,213 份。去掉掩膜名的 `_mask` 后能配齐 1,213 对，验证 250 对 | `nuclick-wbc/raw/hemato_data.zip` 文件名与像素指纹复核 |
| 全轮 | KRD-WBC 600 张、Warty Pig 285 张、BCCD 训练 205 张、LISC 训练 180 张、Aslan 100 张 | ✓ 数量正确。Warty Pig 为原视野，论文使用裁剪及增强版本。KRD、Warty Pig 分别有 1、7 组完全重复 | 本地各库 `pixels.tsv`、`exact.json`；DinoBloom 第 3–4 页 |

### E1 · 真实跨域颜色距离与重染回升

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E1 | 六库可以统一为五类成熟白细胞 | ✓ 有共同类别，但需固定杆状核中性粒细胞是否合并、反应性淋巴细胞是否纳入。不同决定会改变样本数 | 本地六库类别清单，具体数量见后文 |
| E1 | Raabin Train 10,175、TestA 4,339、TestB 2,119，TestB 仅两类 | ✓ TestB 含中性粒 1,971、淋巴 148。原文指出相机和显微镜类型都发生变化 | [Raabin-WBC](https://pmc.ncbi.nlm.nih.gov/articles/PMC8782871/) 表 7、Classification results；本地裁剪清单 |
| E1 | Raabin 核胞质完整标注 927 张，重新按 70/30 划分 | ✗ 927 张正确，但发布包已有训练 **739**、测试 **188** 的完整三类划分 | 本次交叉读取 `GroundTruths_bmpformat.rar` 和 `GrTh.rar` |
| E1 | SSLSeg D1、D2 分别 300、100 张，专家手绘三类掩膜 | ✓ 发布说明明确核、胞质与背景，红细胞归背景。D1 有一组原图重复 | [官方 README](https://github.com/zxaoyou/segmentation_WBC/blob/master/README.rst)；本地 `sslseg/exact.json` |
| E1 | SSLSeg D2 全部 100 张作目标，同时输出完整 4×4 分割迁移矩阵 | ✗ 全部留作目标就没有独立的 D2 训练集，无法计算 D2 作源及其域内分数 | 方案 E1 数据、步骤 2 和输出要求 |
| E1 | HemaRAI 支持五类跨域分类掉 20–60 点的量级 | ✓ 大致符合，但个别方向会超过 60 点。DinoBloom-S 从 0.995 到 MLL23 的 0.671、Raabin 的 0.341，分别掉 **32.4、65.4 点** | [作者论文 PDF](https://jaishrm07.github.io/hematology-fm-robustness/static/paper.pdf) 第 4–5 节、表 1；[作者结果表](https://github.com/jaishrm07/hematology-fm-robustness) |
| E1 | 复现 DinoBloom-L 掉到第 10 名的现象 | ✗ 文献确实如此，但 E1 只测 DinoBloom-S/B，原文两者在 MLL23 分别排第 2、第 9。当前模型集合无法复现第 10 名这个排名 | HemaRAI 表 1、附录 A.14 |
| E1 | SADA 用 SNMF 和第 99 百分位缩放进行染色迁移 | ✓ 公式正确。原文从训练批次的其他染色簇取矩阵，未见目标域留作测试。E1 直接学习目标域颜色属于协议改动 | [SADA](https://arxiv.org/abs/2412.02976) 第 III-A 节式 1–3、第 IV 节；[官方仓库](https://github.com/AnoK3111/SADA) |
| E1 | Lab Wasserstein 距离有文献依据 | ✓ Nadeem 等在 Lab 空间进行颜色分布插值。将域间距离用于预测血细胞性能跌落是本轮提出的用法 | [Nadeem 等](https://arxiv.org/abs/2006.14566) 第 2–4 节 |
| E1 | 分割掉 15–35 点，颜色相关系数 0.4–0.7，重染恢复 5–20 点 | ? 未找到同协议的直接数字。SADA 四域平均 macro-F1 从 ERM 的 63.2 到完整方法的 68.6，含表征训练和对齐。Stain Mix-Up 骨髓 mask AP 从 49.6 到 52.1，任务和指标均不同 | SADA 表 I；[Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11) 表 2 |

### E2 · 合成颜色偏移

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E2 | KU 患者级测试集为 5,765 张、13 类 | ✓ 患者表实际关联 31,484 张、276 个编号。另有 4 张未连接图，不应按物理目录补划分 | `ku_optofil_pbc/raw/metadata_with_patient_level_splits.csv`；[KU 原文](https://pmc.ncbi.nlm.nih.gov/articles/PMC13005019/) |
| E2 | Stain Mix-Up 在骨髓实验使用三个染色基底 | ✓ 原文明确为亚甲蓝、伊红、天青，浓度扰动参数 δ=0.5。**新核到作者公开代码默认 `K=2`，仅处理 H&E 的基底排序** | Stain Mix-Up 第 2、3.2 节；[作者 utils.py](https://github.com/aetherAI/stain-mixup/blob/main/stain_mixup/utils.py) |
| E2 | 基底线性插值、浓度缩放来自原文 | ✓ 公式方向正确。方案把 α 定义为目标权重，与原文符号方向相反但等价。作者代码还对插值后的染色向量重新归一化 | 原文式 2–4；[作者 augment.py](https://github.com/aetherAI/stain-mixup/blob/main/stain_mixup/augment.py) |
| E2 | 浓度范围 0.4–1.8 可代表临床酸碱染液比例变化 | ? 原文骨髓实验采用 0.5–1.5 的浓度扰动。没有核到该范围与临床 pH 或实际染液配比的标定关系 | Stain Mix-Up 第 3.2 节 |
| E2 | ImageNet-C 使用五档严重度 | ✓ 原文每种扰动五级，另有干净图。方案轴 A、C 可按此组织，灰度和 Solarize 目前各只有一个强度 | [ImageNet-C](https://arxiv.org/abs/1903.12261) 第 2–3 节 |
| E2 | 同一图像的染色版本可以检查预测与特征稳定性 | ✓ 有直接先例 | [Stain-invariant SSL](https://arxiv.org/abs/2211.07590) 第 III 节及补充材料 Cross-Stain Consistency |
| E2 | 强偏移普遍掉 10–40 点，退化整体单调 | ? 是可检验的预期。HemaRAI 第 5 节反而报告其合成染色扰动未复现真实跨库崩塌，未提供足够参数证明与本轮 A/B/C 轴等价 | HemaRAI 第 5 节；Stain Mix-Up 表 2 |

### E3 · 自然图像增强诊断

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E3 | DinoBloom 默认使用 ColorJitter `(0.4,0.4,0.2,0.1)`、概率 0.8，灰度概率 0.2 | ✓ 当前官方代码正确，HEDJitter 确实被注释 | [custom.yaml](https://github.com/marrlab/DinoBloom/blob/main/dinov2/configs/train/custom.yaml)、[augmentations.py](https://github.com/marrlab/DinoBloom/blob/main/dinov2/data/augmentations.py) |
| E3 | Solarize 阈值 128、概率 0.2 | ✓ **仅第二个全局视图启用**。单独强制施加时需要标为单项扰动 | 官方 `augmentations.py` 的 `global_transfo2_extra` |
| E3 | 备用 HEMA 的 ColorJitter 参数为 `(0.3,0.2,0.3,0.15)` | ✓ 同时灰度概率为 0.1 | 官方 `DataAugmentationHEMA` |
| E3 | Kang 的病理实验发现强 ColorJitter 有害，灰度化有效 | ✓ 表 7 中相应强、弱 jitter 配置的 CoNSeP mPQ 为 50.51、51.61。实验采用 Barlow Twins 和组织病理数据 | [Kang 等 CVPR 2023](https://openaccess.thecvf.com/content/CVPR2023/papers/Kang_Benchmarking_Self-Supervised_Learning_on_Diverse_Pathology_Datasets_CVPR_2023_paper.pdf) 第 5.6 节、表 7 |
| E3 | 平衡类别后仍能从冻结特征识别数据来源，预期 85%–99% | ✓ **找到更直接的血细胞证据**。HemaRAI 附录 A.1 在四域平衡五类后，11 个编码器识别来源的准确率为 99.0%–100%，平均 99.7%。单独固定一种细胞，平均仍为 99.0% | [HemaRAI](https://arxiv.org/abs/2608.25148) 附录 A.1 |
| E3 | 归一化后来源准确率下降 15–40 点，增强越界 30%–70%，物理混合越界低于 10% | ? 没有找到同口径的文献数值。越界比例还取决于怎样定义真实颜色分布的 99% 范围 | HemaRAI 附录 A.1；Kang 表 7；方案 E3 |
| E3 | WBCAtt+ 有 10,298 张，人工修订，掩膜一致性 mIoU 94.64% | ✓ 数值正确。94.64% 衡量不同标注者之间的一致性。原文表 4 的最佳五组件模型 mIoU 为 92.81% | [WBCAtt+](https://arxiv.org/abs/2605.19692) 第 3.2 节、表 4 |

### E4 · 分类与分割统一基线

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E4 | DinoBloom-S 在 BMC 的线性探针 wF1 85.7%、bAcc 71.4% | ✓ 引用准确。同表 DINOv2-S 为 68.1%、44.9%，ResNet-50 为 64.1%、39.6%。本地划分和正则选择方式有所不同 | DinoBloom 表 3、第 5 页 |
| E4 | Raabin TestA 分类超过 90% | ✓ 量级有依据。原发布论文表 8 的监督训练 ResNet-50 accuracy 为 99.10%。冻结探针的 macro-F1 仍需实测 | Raabin-WBC 表 8 |
| E4 | MDS-BM 25,009 张、32 类，70/30 分层并逐类抽 5 张 | ✗ 总量正确。最少三类全库分别只有 **1、3、4 张**，无法同时提供五张支持样本和独立测试样本 | `runs/_dedup/mds-bm/pixels.tsv` 重新按标签计数 |
| E4 | WBCBench 2026 有 55,002 张干净图，phase2_test 16,467 张 | ✓ 干净图第二阶段训练 24,897、验证 5,350、测试 16,467。最少的训练类 PLY 有 11 张 | 本地 `pristine` 清单、[发布卡](https://huggingface.co/datasets/Xin-Tian/wbcbench2026) |
| E4 | CytologIA 有 69,168 张原图、75,437 个框、23 类，第一名使用 16 像素边距 | ✓ 重新连接原始 CSV 和比赛名单，训练 52,748 框、测试 22,689 框。第一名训练和推理代码都能查到 16 像素。其完整流程还使用 YOLOX 检测和模型集成 | [比赛仓库](https://github.com/Trustii-team/Cytologia)、[第一名训练代码](https://github.com/MPWARE-TEAM/Cytologia/blob/main/notebooks/Train-Classifiers.ipynb)、本地 `cytologia_labels.csv` |
| E4 | BM-Cells49 2,466 张、27,587 个实例，按 P 目录自行留出 20% | ✓ 数量正确。**原包内已有官方五折表**。第一折训练 1,956 张、测试 510 张，389/98 个 P 编号，交集为零 | 本次读取 `BMCELLS49.zip` 内 `annotation.json`、`five_fold_split.xlsx` |
| E4 | BBBC041Seg 1,328 对，独立评测混合血细胞前景 | ✓ 本地数量和单列语义正确。原始像素标注的制作流程仍未核清 | [发布仓库](https://github.com/Deponker/Blood-cell-segmentation-dataset)、本地数据集笔记 |
| E4 | DINOv3 分割使用冻结 patch 特征、可训练 BN 和线性层，AdamW 扫六组参数 | ✓ 学习率、权重衰减和分割分辨率对齐方式正确。Fine-S 的确使用 sklearn LogisticRegression，但其分类也使用约 1,024 个 patch，本轮统一 224 属于改动 | [DINOv3](https://arxiv.org/abs/2508.10104) 第 6.1 节、附录 D.1、D.7 |
| E4 | DINOv3-S 训练使用 Gram anchoring 保护密集特征 | ✗ **原文第 5.2 节明确写明，小模型蒸馏时没有使用 Gram anchoring。** 这一技术用于大教师模型训练 | DINOv3 第 5.2 节 Model Distillation |
| E4 | DinoBloom 训练时去掉了 local crop | ✗ 准确说法是移除全局与局部视图之间的损失。当前配置仍生成一个局部视图，只有局部视图数大于 1 才累计局部损失 | DinoBloom 第 2 节；官方 [ssl_meta_arch.py](https://github.com/marrlab/DinoBloom/blob/main/dinov2/train/ssl_meta_arch.py) |
| E4 | 5-shot 分类和分割预计分别恢复 15–35、10–25 点 | ? 未核到同任务、同标签空间、同样本预算的直接依据。[JPI 2024](https://pmc.ncbi.nlm.nih.gov/articles/PMC11648780/) 表 5 的平均 accuracy 从 0.59 到 0.89，但采用每域最多 100 张与微调、颜色处理的组合 | JPI 2024 Methods、表 5；[原型网络](https://arxiv.org/abs/1703.05175) 第 2 节 |

## 意见

### R1 [硬线] 现有划分会让部分测试细胞进入训练或后续预训练

- 涉及：E1、E2、E3、E4，以及 R002 共用的预训练池。
- 依据：本次实际对照了 Raabin 的两个分割包和分类裁剪清单。完整三类分割训练集的 739 张中，有 738 张能按细胞文件名匹配分类 `Train`。完整三类测试集的 188 张中，有 184 张匹配 `TestA`。如果重新随机抽 278 张做分割测试，同时将分类 `Train` 全部用于预训练，就会打破已有隔离。另有 WBCAtt+ 的 **10,298 张全部能通过母图名匹配 Acevedo**，两个库独立随机划分也会造成同一细胞跨任务混用。E1 的 `TestA → TestB` 若直接拿 TestA 训练分类头，又会把其他卡的正式测试集用于训练。
- 建议怎么改：四张卡共用一份母图和划分清单，在第一次拟合探针前固定。具体按以下规则处理。

| 数据 | 固定处理办法 |
|---|---|
| Raabin | 沿用发布分割包的 739/188。分类使用 `Train` 训练，同一两类分类头分别测 TestA 和 TestB。不要拿 TestA 拟合头。 |
| Acevedo / WBCAtt+ | 五类共同母图按 WBCAtt+ 的 train/val/test 同组。剩余三类另做分层划分。若坚持 Acevedo 70/30，需先统一协调两库母图，并披露对发布划分的改动。 |
| BMC、CytologIA、WBCAtt+ | 保留测试侧，移除与其重复的训练或验证记录。分别有 1、53、6 组。BMC 的坏图另行隔离并记录。 |
| AML-Hehr、MLL23、HRLS、SSLSeg、KRD | 拆分前先把完全重复和已确认同一细胞的不同版本归组。AML-Hehr 两个患者目录的相同图单独处理。MLL23 的近重复候选先核实，不能凭哈希距离批量删图。 |
| SSLSeg D2 | 既然要 4×4 迁移矩阵和 5-shot，就固定独立训练、测试部分，例如 70/30。全量 100 张均不进预训练。 |
| BM-Cells49 | 直接采用原包 `fold1train` 和 `fold1test`，符合本轮单次探索，不需重做五折。 |

E1 的目标染色模板只从目标训练部分取无标签图像。E2 的远端染色基底、E3 的真实颜色范围及统一参考基底也只从训练部分估计。分类正则、分割六组超参数均用独立验证部分选择。

**R001 的结果还要指导 R002 方法设计。** 用于反复诊断、挑方法和画每 500 步曲线的数据应标为开发集。最终测试集留到方法和 checkpoint 确定后统一评一次。预先固定好的一组颜色强度可以一次性评测，但不能看完测试曲线再选强度或修改配方。

### R2 [跑不通] E4 的完整 0-shot / 5-shot 表有些格子无法计算，部分提升也不能直接相减

- 涉及：E1、E4。
- 依据：MDS-BM 的 `Dysplastic megakaryocyte` 只有 1 张，`Histiocyte` 3 张，`Megaloblastic late erythroblast` 4 张。标准 70/30 分层在单例类上就会失败。Raabin TestB 没有独立的第二设备训练折。E4 跨域分类零标注测五类，目标域少样本却按全类别抽样，直接相减时类别难度已经变化。另有 BM-Cells49 和 BBBC041Seg 没有已指定的同语义外部训练源。方案尚未定义研究员要求的域内 0-shot 如何计算。
- 建议怎么改：把总表按实际可计算的协议列清楚，保留原有数据和任务。

| 评估栏 | 具体口径 |
|---|---|
| 域内全量 | 同库训练折训头，独立留出集评测。单列全量监督参考。 |
| 域内 0-shot | 以 R002 预训练见过该数据来源为域内定义，使用其他库的同语义源头直测该库留出集，目标库不给标签。没有同语义源的格子标 `N/A`。 |
| 跨域 0-shot | 来源未进入 R002 预训练池，源库训头，目标库零标签直测。明确源库、目标库和共同类别。 |
| 5-shot | 在目标训练折抽取支持样本。对照 0-shot 时，类别、测试图、指标完全相同。全类别 5-shot 另列。 |
| 无法形成完整对照 | 标 `N/A` 并写原因，不补零、不混入雷达图平均值。 |

具体还有四处需要落实。

1. **MDS-BM** 保留 32 类原始统计。五样本评测仅对能够提供 5 张训练图和独立查询图的类别计算，目前最多 29 类。三类极少样本单列，不擅自合并。全量分类也须明确哪些类别具有独立测试样本。
2. **Raabin TestB** 保留两类零标注迁移主结果。如要测第二设备 5-shot，需提前另定支持集和查询集，保留一份可与它配对比较的零标注成绩。
3. **分割** WBCAtt+ 的五组件成绩只在相应标签齐全时计算。三类互测需明确空泡、红细胞、血小板如何映射。BM-Cells49、BBBC041Seg 可保留各自全量和 5-shot，缺少同语义源时不填跨库零标注成绩。
4. **5-shot 调参** 不能额外使用整份目标验证集标签挑正则和学习率后仍称只用了五张。用源域预先定好的超参数，或仅在支持样本内部完成选择。ResNet-50 分类使用全局平均池化特征，它没有 CLS token。

### R3 [偏离原话] 预训练表实际是调整后的 13 源方案，不能作为原版 12 源直接锁定

- 涉及：E1、E2、E3、E4 的域别定义及 R002 预训练池，不拦独立的冻结模型诊断。
- 依据：研究员原话建议直接采用 DinoBloom 的 12 个训练来源。论文图 1 的 13 队列去掉 Acevedo 后，包含 Chula，且 LISC、Aslan 各自独立。当前方案缺 Chula、另加 KRD-WBC 和 Raabin Leukemia。官方仓库现在列出这两个库，只能证明它们被资源表收录。尚无证据证明原论文实际用过。`ask.md` 中也未找到研究员单独确认 Warty Pig 的记录。
- 建议怎么改：把表头改为“本地可用的调整版 13 源，计划 100,033 张，待研究员确认”，把原版来源、缺失项、新增项、版本差异分列。保留现有抽样方案供研究员拍板。如果研究员要求严格复刻，再补齐 Chula 并调整新增来源。删除没有记录依据的“按研究员确认保留”。

同时把两种域别拆开记录。一个是该数据源是否参加我们规划的 R002 预训练，另一个是当前冻结模型是否曾接触它。尤其是 Raabin、MLL23、AML-Matek，已有文献明确提示 DinoBloom 的预训练暴露。不能凭我们新划出的测试集认定原版权重没有见过其中的图。

### R4 [建议] 收紧颜色因素的解释，避免把恢复率当作颜色造成损失的占比

- 涉及：E1、E2、E3。
- 依据：真实跨库重染同时受到分解误差、颜色迁移质量、背景、倍率及类别组成影响。重染没有恢复性能，不能推出颜色毫无作用。HemaRAI 附录 A.1 还报告，来源识别准确率与平均跨域掉点的相关系数约为 −0.09。模型能认出数据来源，不足以解释哪个模型迁移较差。
- 建议怎么改：保留恢复率，但称为“该重染方法恢复的分数比例”。原始跌落小于或等于零时不计算比例，保留绝对分差。相关系数用 `|ρ| < 0.2` 表示弱相关，强负相关另列。分类六域只有 15 个无方向域对，分割四域只有 6 个，双向迁移共享同一个颜色距离，作图时标出方向，不把它们当成完全独立的样本。

E2 的 A/B 轴还应保留一次**原图与无扰动重构图的差异**。即使 α=0、浓度系数为 1，SNMF 重构也可能改变图像。先量出这部分误差，才能解释后面的下降。浓度轴分别从 1 向变浅和变深两个方向排列。ColorJitter 固定同一图各档的随机方向和操作顺序，灰度及 Solarize 作为单点对照。

E3 的“99% 真实颜色范围”须提前写明计算规则和阈值来源。染色矩阵先统一向量长度并匹配顺序，再比较浓度。越界结果只表示偏离本轮六库的观察范围，不直接判定医学上不可能出现。

### R5 [建议] 修正论文归因，并把尚无同口径证据的数字明确标成探索预期

- 涉及：E1、E2、E3、E4。
- 依据：DINOv3 第 5.2 节明确说明蒸馏学生模型时没有使用 Gram anchoring。DinoBloom 论文明确移除的是局部损失。HemaRAI 的 ECE 0.004→0.35 是多个编码器和目标域的汇总，不能写成 DinoBloom 单模型的数值。Kang 的增强实验使用组织病理和 Barlow Twins。
- 建议怎么改：保留 E4 的 DINOv3-S 分割比较，将预期依据改为“大教师模型经过密集特征优化，小模型通过蒸馏学习教师表征”。E1 改为检查 S/B 的跨域排名变化。E2、E3 将“当前公开源码启用这些增强”和“历史发布权重实际采用这些参数”分开写。保留 ρ、回升幅度、越界率和 5-shot 增益的预期数字，标明是本轮事前估计，不作为复现成功门槛。

## 记为局限，不拦

- **患者隔离**：AML-Matek、Acevedo、MLL23、HRLS、MDS-BM 和本地 BMC 无法从现有输入稳定恢复全部患者对应关系。按已有发布划分或图像分层执行，并注明局限。MLL23 原文明确存在同一细胞的不同焦点和裁剪版本，需要核查明显近重复。
- **预训练暴露**：原版 DinoBloom 的逐图训练名单仍未获得。RedDino 第 2.1 节也列入 Raabin、BCCD 等公开血液数据。跨域探针结果可以报告，不能统一宣称所有编码器都从未接触目标来源。
- **掩膜质量**：WBCAtt+ 经过人工修订和复核，Raabin 核掩膜有半自动步骤，NuClick 包含合成重叠场景。KRD-WBC、BBBC041Seg 的详细专家制作流程仍未核实。按实际证据标注即可。
- **重复次数**：一套主划分、三次支持集采样符合探索阶段要求。标准差只表示支持样本抽取造成的波动。
- **资源**：四张 RTX 3090 的配置属实，冻结模型分批提取特征的方案可行。9.5 GPU·小时是估计值。原版 Stain Mix-Up 第 3.2 节报告其 CPU 单图 SNMF 分解耗时为 1.14 或 2.40 秒，虽不能直接套用到本轮小图，但说明重染预处理不能忽略。本轮尚无实测吞吐，不能保证 2.5–3 小时完成。

## 顺手核实的事实

### 五类分类数据到底有多少

以下为本地原始清单重新统计，尚未扣除查重记录。两种口径都仅纳入普通淋巴细胞、单核、嗜酸、嗜碱和相应中性粒细胞。

| 数据集 | 分叶核中性粒单列时 | 合并杆状核中性粒时 |
|---|---:|---:|
| Acevedo | 原发布五类目录共 10,298 张 | 同一目录已包含不同中性粒亚型 |
| Raabin Train / TestA | 10,175 / 4,339 | 原发布未分亚型 |
| KU 患者级 train / test | 18,613 / 4,866 | 18,764 / 4,898 |
| HRLS 全库 | 10,327 | 10,426 |
| AML-Matek 全库 | 14,713 | 14,822 |
| MLL23 全库 | 18,276 | 18,963 |

Acevedo 的中性粒目录实际包含 `SNE` 1,646 张、`BNE` 1,633 张和 `NEUTROPHIL` 50 张。因此若保留 Acevedo 原有五类目录，其他库合并普通杆状核和分叶核中性粒更容易保持一致。类别映射需在首次运行前固定。

E3 还要留意平衡抽样上限。AML-Matek 全库嗜碱细胞只有 **79 张**，80% 训练部分约 63 张。若六库五类严格等量，训练子集会受这个最小类别限制。报告实际每类样本数即可。

### 可直接定位的数据异常

| 数据 | 已核实的记录 | 处理 |
|---|---|---|
| BMC | `pixels.tsv` 编号 39006 和 78113 像素完全相同，训练标签 20（PMO），测试标签 12（MON） | 保留测试记录，训练侧隔离，注明异标 |
| BMC | `train-00007-of-00012.parquet` 第 3822 行，从 0 起，标签 13（MYB） | 严格解码失败，单列坏图，不静默放宽解码规则 |
| AML-Hehr | 编号 13415、18728，像素相同，患者目录不同 | 在患者划分之外检查这组重复 |
| SSLSeg | D1 的 `112.bmp` 和 `139.bmp` 完全重复 | 同组划分 |
| WBCAtt+ | 训练与测试重复 4 组，验证与测试重复 2 组 | 保留测试侧，分别处理训练和验证侧 |
| CytologIA | 143 组完全重复，其中 53 组跨比赛划分 | 先按母图隔离，再裁框 |
| KRD-WBC | 600 对图像掩膜，599 种像素内容，类别 CSV 有 3 个 `Imaeg` 错拼 | 按实际编号核对映射 |

### 权重与服务器

- `/proc/driver/nvidia/gpus/*/information` 确认有 4 张 NVIDIA GeForce RTX 3090。当前只读环境的 `nvidia-smi` 无法连接驱动，未核到实时空闲显存。
- `/public/home/jjhe/models/dinobloom/` 已有 DinoBloom-S/B 权重。
- `/public/home/jjhe/home/hema-foundation/models/` 已找到 RedDino-S、DINOv2-S、ResNet-50 权重及 DinoBloom 多种规格。**RedDino-S 无需按缺失模型处理。**
- 已检查的模型目录没有找到可用的 DINOv3-S 权重。执行 E2、E3、E4 前需确认对应权重可访问。RedDino-S 本地配置还写有固定输入 224，分割使用 448 时需确认位置编码插值和 patch 特征输出。
- `research/datasets/_verdicts.json` 当前不存在，未查到研究员已经否决的具体数据集用途。WBCBench 本地 LICENSE 第 4 条允许在论文或报告中展示最多 10 张单图并引用出处，第 5 条要求引用 Tian 等 ISBI 2026 论文。仍须遵守本项目医学图像不进 Git 的要求。

本次仅进行只读核实，未运行实验，未修改方案、数据、权重或任何文件。
