# R003 检索任务：DINO 系预训练前沿（含本地 13 篇精读）、密集特征与血细胞长尾/染色诊断机制

## 这次检索要支撑什么决定

本轮将在全新锁定的无泄露数据协议（`research/datasets/PROTOCOL.md` v1.1，涵盖 7 域内分类 + 12 跨域分类 + 5 域内分割 + 4 跨域分割 + Few-shot/Zero-shot）上，彻底推倒重来，设计一套**一晚上 4×RTX 3090（24GB）+ 96 核 CPU 并行跑完的高质量探索性实验方案**，为开发“面向血细胞显微图像、兼顾全局分类与密集分割且稳健可靠的 DINO 系新预训练方法（主要对标 DinoBloom，参考 RedDino）”寻找可信的梯度与线索。

这次检索具体要支撑四个核心决定：
1. **逐篇摸清本地 `/public/home/jjhe/home/hema-agy/dino-papers/` 全部 13 篇论文的动机、完整方法与续训可行性**：判断其中哪些核心机制可以直接或改良后迁移到 `DINOv2-S/14` 的 10 万张血细胞图、~4,000 步领域续训，哪些适合解决“分类 vs 分割（dense feature）”权衡或“长尾/冗余数据”问题。
2. **补齐近 2–3 年（2024–2026）顶会/顶刊/大厂技术报告中 DINO 系预训练的外部关键进展**：特别是本地目录尚未涵盖的 ① 密集空间特征 / patch 自蒸馏 / 局部-全局权衡改进、② 面向长尾/不平衡/高冗余数据的自监督学习机制（如原型/Sinkhorn 等分偏置、KoLeo 排斥替代、数据密度加权、编码率/图谱/生成树正则等）、③ 颜色/染色不变性与等变性解耦机制。
3. **为 R003 预训练对照实验筛出 3–5 个机理真正不同、可落地、互不冗余的候选预训练变体**（含 `SimDINOv2` 复核 + 至少 1 个密集特征方向 + 至少 1 个贴合血细胞长尾/冗余特性的方向）。
4. **为现成基础模型（DINOv2、DINOv3、ResNet、DinoBloom、RedDino、MAE）的系统探查、bad case 分析与客观颜色/染色偏移探针提供顶会级科学诊断手段**（如何客观检验模型是否真正对染色稳定、深层表征几何/注意力/快捷键诊断怎么做，而不是预设“颜色增强一定不好”）。

## 严格门槛与阅读深度要求（务必执行）

- **来源档次硬门槛**：除本地 `dino-papers/` 里的 13 篇外，外部大规模检索**只收录顶会**（`CVPR`、`ICCV`、`ECCV`、`NeurIPS`、`ICML`、`ICLR`、`AAAI`、`MICCAI`）、**计算机/医学影像顶刊**（`TPAMI`、`IJCV`、`JMLR`、`TMLR`、`MedIA`、`IEEE TMI`、`Nature` / `Nature Medicine` / `Nature Machine Intelligence` / `Nature Computational Science`）及**知名大厂/大组技术报告**（Meta FAIR、Google DeepMind、Apple、Microsoft、NVIDIA、Owkin、Paige、Helmholtz/Marr Lab）。**严禁收录普通 workshop、弱期刊或未经验证的低质量 arXiv 论文**。
- **数值口径**：所有论文报告的数字一律只标“作者报告，参考，未本地验证”，绝不作为结论前提。
- **两级阅读深度规定**：
  1. **必须逐篇读全文（Motivation + 完整 Methods 含核心公式/损失/架构改动 + 关键消融 + 作者自述局限，绝不能只读 Abstract）**：
     - **A 组（强制全部 13 篇）**：`/public/home/jjhe/home/hema-agy/dino-papers/` 里的全部 13 个 PDF 文件，必须用脚本提取文本并逐篇精读（禁止只读摘要），并在 `search.md` 中单开一节 `## 本地 dino-papers 逐篇精读（13 篇全覆盖）` 逐篇交回卡片（不受 10 篇外部卡片上限限制）：
       1. `CODI - arXiv.pdf`
       2. `Curia-2 - MICCAI 2026.pdf`
       3. `Data Density Scaling Laws for Image Self-Distillation - arXiv.pdf`
       4. `EO-DINO - Self-Distillation with No Labels for Earth Observation.pdf`
       5. `FINO - arXiv.pdf`
       6. `Franca - CVPR 2026.pdf`
       7. `Growing to See - Efficient Pretraining of Self-Supervised Vision Transformers.pdf`
       8. `Poincar3 - Emergent Multi-View Geometry Through Self-Distillation.pdf`
       9. `ReCoCo - From Patches to Compositions for Visual Representation Learning.pdf`
       10. `Scalable Patch-Level Self-Supervised Learning.pdf`
       11. `Soft Equivariance Regularization - ICLR 2026.pdf`
       12. `The Locality Trade-off in Masked Patch Self-Distillation - arXiv.pdf`
       13. `Vision Pretraining for Dense Spatial Perception.pdf`
     - **B 组（外部检索中的顶会 + DINO 直接相关核心工作）**：2024–2026 顶会/顶刊/大厂技术报告中直接改进 DINO/DINOv2/DINOv3 预训练目标、密集 patch 表征、原型/Sinkhorn/KoLeo 正则、或长尾自监督预训练的高相关论文，必须读全文（至少涵盖 Motivation、Methods 公式与关键消融）。
  2. **读方法和实验设置（知晓核心 Motivation + 关键实验做法）**：
     - 相邻领域（病理、遥感、显微影像）的 DINOv2/v3 领域续训报告，以及顶会视觉基础模型诊断探针（bad case 归因、域/颜色敏感度客观探针、表征几何分析）论文。
- **每篇本地 PDF 与外部核心论文都必须明确写清**：
  1. 作者的 **Motivation / 核心 Idea**（抓住了 DINO/SSL 里的什么具体问题？）
  2. **核心 Methods**（损失函数/正则项/视角/头结构/采样改动，具体到公式或可实现机制）
  3. **对我们场景的可行性备注**（仅客观陈述条件：它需要从头训还是支持从 `DINOv2-S/14` 续训？对 batch size、分辨率、显存或额外模块有何依赖？能否在单卡 RTX 3090 24GB、10 万图、~4,000 步预算下实现单点对照？）
  4. **作者自述局限 / 失败边界**，以及建议 Gemini 亲自精读哪几节。

## 要回答的问题

- **Q1（本地 13 篇全量深挖）**：`/public/home/jjhe/home/hema-agy/dino-papers/` 这 13 篇论文各自发现了 DINO/SSL 的什么问题（Motivation），具体怎么改的（完整 Methods 与核心公式），哪些聚焦于 **dense/patch 特征与局部-全局权衡**，哪些聚焦于 **数据分布/密度/长尾或等变性/几何**，哪些能干净地以“单机制变体”接入 `DINOv2-S/14` 的 10 万血细胞 ~4,000 步续训？（深度：**全部 13 篇必须读全文与关键附录**）
- **Q2（外部顶会：DINO 系密集特征与全局-局部兼顾）**：除本地 13 篇及 R002 已查过的（DINOv3 Gram、TIPSv2 iBOT++、NeCo、CAPI、SINDER、Registers）外，2024–2026 顶会/顶刊/大厂报告还有哪些直接解决 DINO/ViT “分类强但密集分割/定位退化、patch 伪影、空间一致性不足”的预训练或续训方法？（深度：**顶会 + DINO 相关必须读全文及 Methods**）
- **Q3（外部顶会：长尾/不平衡/高冗余数据的自监督与 DINO 改进）**：血细胞数据具有极强长尾分布（如外周血与骨髓中少数幼稚/母细胞/嗜碱细胞不足 1%，而成熟中性粒与红细胞占绝大多数）且单细胞构图高度冗余。近 2–3 年顶会/顶刊在**长尾/不平衡自监督学习（尤其是 DINO/Sinkhorn/KoLeo/原型聚类或编码率/正则化替代）**上有哪些核心发现与方法？具体如何缓解多数类主导、尾部表征被压缩或 Sinkhorn 强行等分/KoLeo 近邻梯度尖峰问题？（深度：**顶会高相关论文读全文与 Methods；经典前置锚点读方法与实验设置**）
- **Q4（外部顶会：SimDINOv2 的延伸与无原型/正则化替代路线）**：核实并补充 `SimDINOv2`（ICML 2025）在密集特征/分割、续训稳定性和不平衡数据上的细节（结合原文与 2025–2026 顶会同类工作，如信息论/编码率/图谱/生成树正则替代 KoLeo 与 Sinkhorn 的方法），看是否有比原始实现更适合小预算血细胞续训的要点或陷阱。（深度：**读全文、算法与消融附录**）
- **Q5（外部顶会：基础模型科学诊断、Bad Case 解剖与客观颜色/染色探针）**：在医学显微/病理或通用视觉顶会中，如何客观、科学地评估冻结基础模型（DINOv2/DINOv3/ResNet/DinoBloom/RedDino/MAE）在“真实跨染色偏移”与“非染色因素（尺度/形态/背景/来源指纹）”下的稳健性，以及有哪些深层表示诊断手段（如 CKA/特征秩/空间自相似/注意力熵/反事实染色变换/子群体 bad case 切片）能帮人类一眼看清 `DinoBloom` 到底错在哪里、对颜色究竟稳不稳定？（深度：**读方法与实验设置**）

## 我已经知道的（不用重复做基础卡片，但可按需补充新缺口或核实）

以下论文在 `R001/search.md` 与 `R002/search.md`（可通过 `./bin/lab lit local` 查阅）已有卡片，**请勿重复浪费篇幅**，仅在回答 Q2–Q5 涉及新角度（如长尾影响、与本地 13 篇的对比、2025–2026 新后续）时引用对比：
- 《DinoBloom》（MICCAI 2024）：已有完整卡片与源码核对（读过原文及官方代码）。
- 《RedDino》（MICCAI 2025）：已有完整卡片，重点做红细胞并删去 local crops/KoLeo、改 centering（读过原文）。
- 《DINOv2》（TMLR 2024）与《DINOv3》（arXiv 2025，Meta FAIR）：已有卡片，含 Gram Anchoring 与冻结评测口径（读过原文）。
- 《Simplifying DINO via Coding Rate Regularization / SimDINOv2》（ICML 2025）：R002 已读 §2–3 与 Algorithm 2，本次请重点补查其在**密集分割、长尾/不平衡数据或续训场景**下的原文细节与 2025–2026 顶会后续工作。
- 《TIPSv2》（CVPR 2026，iBOT++）、《NeCo》（ICLR 2025）、《Virchow2》（arXiv 2024）、《SINDER》（ECCV 2024 oral）、《Vision Transformers Need Registers》（ICLR 2024）、《CAPI》（TMLR 2025）、《Why Prototypes Collapse》（ICLR 2026）、《SIE》（ICML 2023）、《Asymmetry》（CVPR 2022）、《SelfPatch》（CVPR 2022）、《VICRegL》（NeurIPS 2022）、《UNI》（Nature Medicine 2024）、《Phikon-v2》、《Hibou》、《RudolfV》、《Prov-GigaPath》、《Stain Mix-Up》（MICCAI 2021）、《RandStainNA》（MICCAI 2022）、《SADA》（arXiv 2024）、《HemaRAI 2026》（arXiv 2026）：均已在 R001/R002 检索记录中，无需重复建基础卡。

## 方向（三路都要有）

- **本领域（血细胞 / 显微细胞 / 数字病理基础模型与染色诊断）**：hematology foundation model, blood cell self-supervised pretraining, bone marrow cytology DINOv2, stain invariance probe, optical density stain transfer evaluation, rare cell / long-tail microscopy SSL, continual pretraining DINOv2 pathology microscopy, acquisition shift diagnosis.
- **相邻领域（通用视觉 DINO 系预训练、密集表征与长尾 SSL）**：DINOv2 DINOv3 dense representation pretraining, patch-level self-distillation, locality vs globality trade-off ViT, dense spatial perception SSL, equivariant self-supervised learning, prototype collapse / Sinkhorn equipartition bias / unbalanced optimal transport SSL, KoLeo replacement (coding rate, MST, spectral, uniformity), long-tailed self-supervised learning ViT, data density / sample reweighting in self-distillation, diagnosing ViT failure modes / bad cases / patch artifacts.
- **别的领域（遥感/地球观测、单细胞/荧光显微、统计/信息论表征几何）**：Earth observation / remote sensing DINO continual pretraining (multi-scale dense + class-imbalanced scenes), cell painting / fluorescence microscopy batch effect vs biological signal disentanglement, information-theoretic coding rate / effective rank / anisotropy / subspace intervention / imbalanced clustering & partial optimal transport in representation learning.

## 不要的

- 垃圾论文、水刊、未经同行评议且非知名大组/非本地目录的低质量 arXiv 预印本、纯临床应用/直接套用现成网络刷分的工程文。
- 2021 年以前的非经典方法（除非是极少数必须核对的诊断方法原出处）。
- 依赖文本配对（VLM / CLIP-only）或强依赖 3D 多视角几何相机位姿、完全无法迁移到 2D 纯视觉血细胞显微图像的方法（注：本地 `dino-papers/` 中的论文仍须逐篇完整读完，若某篇强依赖 3D/多模态则在可行性备注中客观写明即可）。
- 只做下游有监督微调、检测器头或纯后处理上采样且完全不涉及预训练/表征诊断的论文（除非其诊断发现直接揭示了 DINO 预训练特征的缺陷）。
