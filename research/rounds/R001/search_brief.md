# R001 检索任务

## 这次检索要支撑什么决定
1. **敲定全课题数据集分工**：明确 DinoBloom 预训练所用的 12/13 个公开数据集原貌与官方测试集切分（尤其 BMC、AML-Hehr），以及我们本地 48 个数据集中哪些具备高质量专家标注、适合作为“域内 / 跨域 × 分类 / 分割（0-shot & 5-shot）”评估基准，排除机器/伪标签自动生成标注的误用。
2. **设计 R001 颜色影响验证实验**：确定衡量不同血细胞数据集之间“颜色/染色差异”的同行公认指标、目标域染色迁移回升（stain transfer/normalization）做法、可控合成染色偏移生成方法，以及如何设计诊断实验证明自然图像 ColorJitter 不适合血细胞染色先验。
3. **对齐下游评估协议**：确认 DinoBloom 与 DINOv3 在分类与语义分割（含 0-shot、5-shot、线性探针、kNN / 原型）上的标准评测写法，确保 R001 诊断实验与后续 R002 预训练对比口径一致。

## 要回答的问题
- Q1 **DinoBloom 精确预训练配方与数据清单**：DinoBloom（MICCAI 2024）预训练的 13 个数据集逐一叫什么、各自样本量多少、其中哪些是公开可下载的（对应我们本地哪 12 个）、BMC 和 AML-Hehr 的训练/测试集如何切分避免泄露？其官方仓库（`marrlab/DinoBloom`）或论文中实际使用的**数据增强完整参数**是什么（ColorJitter 参数、RandomGrayscale、Solarize、GaussianBlur、local crops 是否关闭等）？（深度：要正文实验设置、附录和官方代码配置）
- Q2 **两篇指定论文的方法与实验细节**：《Stain Mix-Up: Unsupervised Domain Generalization for Histopathology Images》（MICCAI 2021）和《Stain-aware domain alignment for imbalance blood cell classification》（SADA，arXiv:2412.02976）各自如何基于 Beer-Lambert 定律做染色分解与混合/迁移？实验用了哪些血细胞/骨髓数据集、哪些基线、什么指标和划分？（深度：要全文方法与实验设置）
- Q3 **颜色偏移量化与 ColorJitter 缺陷的实验手段**：在血细胞显微图像和计算病理领域，同行如何定量度量不同数据集之间的颜色/染色距离？如何设计“真实跨数据集颜色距离 vs 0-shot 泛化跌落 → 染色迁移恢复”与“可控合成染色偏移曲线”实验？有哪些工作系统性地实证过**自然图像 ColorJitter / RandomGrayscale 在医学染色自监督预训练（DINO/DINOv2 等）上的弊端**，他们用了什么诊断实验和指标？（深度：要实验设置与分析手段）
- Q4 **DINOv3 与血细胞/病理基础模型的 0-shot / 5-shot 分类与分割评估协议**：DINOv3（arXiv:2508.10104）和 RedDino（MICCAI 2025）如何评估冻结特征的分类与语义分割？同行在血细胞/病理单细胞与视野图像上如何规范地定义 0-shot（如跨域零样本迁移：源域训线性/原型头，目标域直接测；或无训练 kNN/原型匹配）与 5-shot（目标域每类 5 张样本适配）分类及分割？（深度：要实验设置与附录）
- Q5 **候选评估数据集的标注来源核实**：核实以下本地候选数据集的原始发布论文，确认其标注是否为**血液学/病理专家人工标注**（还是半自动/模型伪标签/SAM 自动生成），以及原论文发布的官方任务是否为分类或分割：
  - 分类候选：Acevedo PBC、AML-Matek、BMC、Raabin-WBC（含 TestA/TestB 两台显微镜设定）、KU-Optofil PBC、MLL23、HRLS、MDS-BM、BMCD-FGCD、CytologIA、WBCBench 2026、Blood5 2026、C-NMC 2019、LeukemiaAttri。
  - 分割候选：Raabin-WBC（核与胞质 GT 包）、KRD-WBC、SSLSeg（Zheng et al. Dataset 1 & 2）、NuClick-WBC、WBC Segmentation（BCCD 核分割）、WBCAtt Plus（重点核实其像素分割掩膜是否由专家手工标注还是半自动/自动生成）、SegPC 2021、PCMMD、BM-Cells49、UNIVALI 2026、BBBC041Seg。

## 我已经知道的（不用再找，请核实）
- 《DinoBloom: A Foundation Model for Generalizable Cell Embeddings in Hematology》MICCAI 2024（arXiv:2404.05022）：我记得它基于 DINOv2 在 13 个公开与内部血细胞/骨髓数据集（约 38 万张图）上预训练，移除了 local-global crop loss（或调整了裁剪策略），保留了类似 DINOv2 的 ColorJitter 等增强；外测用了 Acevedo PBC（11 类或 8 类）和 AML-Hehr（患者级 MIL），内测用了 BMC 80:20 等。（部分凭记忆 + 检索摘要，请核实完整数据集列表与代码里的具体数据增强参数）
- 《Stain Mix-Up: Unsupervised Domain Generalization for Histopathology Images》MICCAI 2021（Chang et al.）：利用 Beer-Lambert 定律转换到光密度（OD）空间并用 SNMF 分解为染色矩阵 W 和浓度图 H，跨样本混合染色矩阵做无监督域泛化，在 H&E 肿瘤分类和骨髓血细胞实例分割上验证。（检索摘要，请核实具体公式与骨髓实验细节）
- 《Stain-aware domain alignment for imbalance blood cell classification》arXiv:2412.02976（Yongcheng Li et al.，Information Fusion）：提出 SADA，结合 Beer-Lambert + SNMF 的染色增强、局域对齐与域不变监督对比学习，在 Acevedo-20、Raabin-WBC、LDWBC、Zheng、SYSU3H 等多域血细胞分类数据集上评测。（检索摘要，请核实具体实现、染色距离/对齐做法和实验设置）
- 《DINOv3》arXiv:2508.10104（Meta AI, 2025）：提出 Gram anchoring 防止密集特征退化，评估冻结表征的分类（线性探针 / k-NN）和语义分割（ADE20K/VOC12/Cityscapes 上冻结特征接线性分类器 + BN，报告 mIoU）。（检索摘要，请核实论文中分类、分割、few-shot 的准确评测细节）
- 《RedDino: A foundation model for red blood cell analysis》MICCAI 2025：面向红细胞的 DINOv2 风格基础模型。（离线题录核到存在，请核实其评测方式和是否讨论了染色/颜色增强）

## 方向（三路都要有）
- 本领域：blood cell foundation model stain shift; DinoBloom augmentation ColorJitter; hematology Wright-Giemsa May-Grunwald-Giemsa stain normalization domain generalization; cross-microscope WBC classification segmentation (Raabin-WBC TestA TestB, Acevedo, Matek, BMC, Zheng SSLSeg, SegPC, WBCAtt Plus); Beer-Lambert optical density blood smear
- 相邻领域：histopathology self-supervised learning ColorJitter harmful vs stain augmentation; Beer-Lambert stain deconvolution Macenko Vahadane RandStainNA StainAug; pathology foundation model batch effect / hospital stain shortcut (UNI, Virchow, Phikon, Kang et al. benchmarking SSL in pathology, Tellez et al. stain normalization vs augmentation)
- 别的领域：color shortcut / texture vs color bias / domain shift quantification in vision foundation models (dataset classification probe, Wasserstein / Frechet / MMD distance in Lab or stain space, synthetic covariate shift sensitivity curve, disentangling nuisance color variation from semantic color cues)

## 不要的
- 纯临床病例报告或无方法细节的纯综述
- 只用黑盒 GAN/CycleGAN 做图像翻译、完全不涉及染色物理/颜色分布定量分析或表征诊断的旧工作（2018 年以前）
- 纯目标检测（bounding box）且与单细胞/视野分类和分割无关的论文
