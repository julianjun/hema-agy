---
round: R003
author: codex
model: gpt-6.1-sol
via: lab ask 20261219-013725-codex-search-R003
at: 2026-12-19 02:02
---
# R003 检索

## 一句话总结

本次检索支持区分五条不同的预训练机制，但没有论文直接证明它们能在“DINOv2-S/14、10 万张血细胞图、约 4,000 步、单张 3090”条件下同时改善分类与分割；最可借鉴的做法是用等预算续训对照分离机制收益，并分别测量语义分类、局部外观与空间对应。

检索先查了本地文献记录，再结合联网检索、离线顶会题录和 `lab lit` 核实。旧文基础卡复用 [R001](../R001/search.md) 与 [R002](../R002/search.md)，本轮重点补读本地全部 13 篇、SimDINOv2 的算法与附录，以及长尾和诊断文献。

**数字口径：以下论文的训练配置、预算、样本规模和结果数字均为“作者报告，参考，未本地验证”。没有运行训练、复现代码或测量本地显存与耗时。** “全文”表示读过正文的方法、实验、消融及相关附录，不表示完成了代码或全部理论证明的审计。

## 分诊表

| 论文 | 会议年份 | 档次 | 和我们的关系 | 建议 Gemini 怎么读 | 我读到 |
|---|---|---|---|---|---|
| [CODI](https://arxiv.org/abs/2610.30639) | NeurIPS 2026 | 主会，有代码 | CLS 向 patch 传递语义，有续训对照 | 精读：§3.2、§5.3–5.4、附录 D.6/F | 全文、关键附录 |
| [Curia-2](https://papers.miccai.org/miccai-2026/0234-Paper6594.html) | MICCAI 2026 | oral，有权重 | 医学图像裁剪、mask 与 KoLeo 替代 | 精读：§2、表2、结论 | 全文 |
| [Data Density Scaling Laws](https://arxiv.org/abs/2610.19013) | arXiv 2026 | 本地指定预印本 | 固定预算下独立图数与重复曝光 | 精读：§3–6、附录 B–E/K/M | 全文、关键附录 |
| [EO-DINO](https://arxiv.org/abs/2612.18500) | 技术报告 2026 | 本地指定，Esri | DINO+iBOT+SIGReg，遥感密集任务 | 精读：§4.6、§6.4、附录 A.4/C | 全文、关键附录 |
| [FINO](https://arxiv.org/abs/2606.05107) | 技术报告 2026 | Meta FAIR，有代码 | 科学图像续训、元数据与生物信号纠缠 | 精读：§3–4、附录 A.4–A.6 | 全文、关键附录 |
| [Franca](https://openaccess.thecvf.com/content/CVPR2026/html/Venkataramanan_Franca_Nested_Matryoshka_Clustering_for_Scalable_Visual_Representation_Learning_CVPR_2026_paper.html) | CVPR 2026 | 主会 | 多粒度原型、空间偏置诊断 | 精读：§2、表2、补充材料 B/D.8 | 全文、独立补充材料 |
| [Growing to See](https://arxiv.org/abs/2610.16817) | 技术报告 2026 | Helmholtz/Google | 渐进加深与逐层注意力诊断 | 精读：§3–4、附录 A.1–A.2/B.2 | 全文、关键附录 |
| [Poincar3](https://arxiv.org/abs/2609.39227) | arXiv 2026 | 本地指定，有代码 | 多视图几何自蒸馏，数据条件不同 | 精读：§3、§5、附录 D | 全文、关键附录 |
| [ReCoCo](https://arxiv.org/abs/2611.24806) | arXiv 2026 | 本地指定预印本 | 区域组成一致性，有 iBOT 续训证据 | 精读：§3、§4.3、附录 B | 全文、关键附录 |
| [Scalable Patch-Level SSL／JEM](https://arxiv.org/abs/2610.10013) | 技术报告 2026 | Meta FAIR | 全 patch 跨视图学习、跨层结构正则 | 精读：方法、消融、附录 A.3 | 全文、关键附录 |
| [Soft Equivariance Regularization](https://iclr.cc/virtual/2026/poster/10009275) | ICLR 2026 | 主会，有代码 | 中层几何等变与末层不变分开 | 精读：§3、表5、附录 A.2 | 全文、关键附录 |
| [The Locality Trade-off](https://arxiv.org/abs/2610.33223) | NeurIPS 2026 | 主会，有代码入口 | 区分外观可读性与空间对应 | 精读：§4–5、附录 F/G/I | 全文、关键附录 |
| [Vision Pretraining for Dense Spatial Perception](https://arxiv.org/abs/2607.05247) | 技术报告 2026 | 本地指定，有代码 | 边界建模与密集空间表征 | 精读：§3–4、消融、附录 A/B | 全文、关键附录 |
| [SimDINO／SimDINOv2](https://arxiv.org/abs/2502.10385) | ICML 2025 | 主会，有代码 | 编码率替代原型目标，本轮专项复核 | 精读：§2–3、表3、算法2、附录 D–F | 全文、算法与消融附录 |
| [T-REGS](https://openreview.net/forum?id=jvObbvshjE) | NeurIPS 2025 | spotlight | 生成树正则替代防坍缩机制 | 精读：§3–5、附录 C/E | 全文、关键附录 |
| [LeJEPA](https://arxiv.org/abs/2511.08544) | 技术报告 2025 | Meta FAIR/Brown/NYU，有代码 | SIGReg 的原始定义与小批次证据 | 精读：§4–6、算法1–2 | 全文、算法与消融 |
| [The Hidden Uniform Cluster Prior](https://arxiv.org/abs/2210.07277) | ICLR 2023 | 主会，经典前置 | 均匀先验与真实长尾的冲突 | 精读：§3–5、附录 E | 方法、实验、关键附录 |
| [P²OT](https://arxiv.org/abs/2401.09266) | ICLR 2024 | 主会，有代码 | 不平衡聚类、软约束与渐进分配 | 精读：§4–5、算法1、附录 F.1 | 全文、关键附录 |
| [DUEL](https://doi.org/10.1609/aaai.v38i10.29040) | AAAI 2024 | 主会 | 高冗余、不平衡数据的记忆库机制 | 精读：方法、附录 D–F | 全文、实现伪代码与资源表 |
| [Exploring Structural Degradation／DSE](https://arxiv.org/abs/2510.17299) | NeurIPS 2025 | 主会，有代码 | 密集退化、无标签诊断指标的边界 | 精读：方法、相关性表、附录 D.4/G | 全文、关键附录 |
| [CrIBo](https://arxiv.org/abs/2310.07855) | ICLR 2024 | 主会，有代码 | 跨图对象级自蒸馏与密集学习 | 精读：§3–4、附录 A/B/C.4 | 全文、关键附录 |
| [Similarity of Neural Network Representations Revisited](https://proceedings.mlr.press/v97/kornblith19a.html) | ICML 2019 | 经典诊断原出处 | CKA 的定义、适用条件与解释 | 读方法和实验设置 | 方法、实验设置与诊断案例 |
| [WILDS](https://arxiv.org/abs/2012.07421) | ICML 2021 | 主会，有代码 | 真实医院/实验批次偏移与验证协议 | 读方法和实验设置 | 总体方法、Camelyon17 设置与附录 E.2 |

## 本地 dino-papers 逐篇精读（13 篇全覆盖）

### L1. [CODI: Improving Self-Supervised Vision Transformers with Cross Distillation](https://arxiv.org/abs/2610.30639) · NeurIPS 2026

- **动机**：图像级 CLS 学到的语义不一定充分传给低注意力 patch。作者分析了最后层注意力读出中的梯度门控，并观察低 CLS attention patch 更容易分割错误。该分析针对特定梯度路径，不能扩大成整个 ViT 的完整因果解释。
- **完整核心方法**：在共享原型坐标下，把教师 patch 分布与同图 CLS 分布混合：
  \[
  \tilde q_{t,i}=(1-\alpha)q_{t,i}^{patch}+\alpha q_t^{cls}.
  \]
  用混合分布监督学生 masked patch，保留 DINO 图像损失与 KoLeo：
  \[
  L=L_{\mathrm{DINO}}+\lambda_1L_{\mathrm{CODI}}+\lambda_2L_{\mathrm{KoLeo}}.
  \]
  **CLS 与 patch 必须使用可对应的共享原型空间**；不是把任意两个独立 head 的输出逐坐标相加。
- **设置与消融**：ImageNet-1K，从头训练 S/B/L；S/14 为 800 epochs、batch 1024、两个全局与八个局部视图。消融比较同图 CLS、随机图 CLS、均匀分布、平均 patch 分布及熵匹配目标；同图语义目标的作用不能只用“变软了”解释。默认 \(\alpha=0.1\)，较大的混合比例会退化。
- **关键数字**：S/14 匹配基线的 VOC mIoU 为 68.3→73.1，ImageNet linear 为 77.9→78.3。续训实验中，原 DINOv2 训练后再加 100k 步 CODI，VOC 为 68.3→71.4，kNN 为 76.9→76.8；同预算 Gram 为 70.2。**作者报告，参考，未本地验证。**
- **作者局限**：CLS 可能同时混合多个物体的语义；大混合比例损害局部辨别；并非所有场景共享最优比例。未见主预训练多种子稳定性证据。
- **对本轮的条件**：保留骨干、增加目标混合在结构上可实现；若现有 CLS/iBOT 使用独立 head，需要先处理共享原型问题。原文支持较长续训，不支持直接断言 4,000 步有效；完整 S 配方在多张 4090 上训练数天，不能整体照搬。
- **代码与精读**：[官方代码](https://github.com/EldercatSAM/CODI)。精读 §3.2、§5.3–5.4、附录 C.1/D.6/F；表5是续训证据，表6–7区分语义传递与简单平滑。

### L2. [Curia-2: Scaling Self-Supervised Learning for Radiology Foundation Models](https://papers.miccai.org/miccai-2026/0234-Paper6594.html) · MICCAI 2026 oral

- **动机**：CT/MRI 图像背景多、解剖构图重复，直接缩小分辨率并沿用自然图像 DINO 配方可能崩溃。作者认为最近邻排斥也可能把临床相近样本推开。
- **完整核心方法**：保留 DINO+iBOT，组合修改数据视图与正则：过滤背景占比过高的输入；裁剪限制背景占比；根据解剖位置采用高斯加权 masking，并修正 crop offset；去除 KoLeo、引入 LeJEPA 的 SIGReg；低分辨率预训练后插值位置编码，再做高分辨率训练。**SIGReg 不是本文新提出的独立正则公式。**
- **设置与消融**：约 228M 张 CT/MRI 切片，B/L/g 模型，低分辨率 256，最后升至 512。B 约 125k iterations、多张 A100；不是 4,000 步小模型续训。下游多次运行是评估头重复，不是多次独立预训练。
- **关键数字**：表2平均分依次为：低分辨率基线 46.9，改 cropping 81.5，去 KoLeo 83.1，加 SIGReg 仍为 83.1，再改 masking 为 83.3。**不能把去 KoLeo 的 +1.6 归给 SIGReg。作者报告，参考，未本地验证。**
- **作者局限**：更大模型的增益逐渐减小；密集能力主要展示相似度图，没有对应的定量分割证据。文中“保持临床聚类”的解释不是血细胞长尾召回已改善的证明。
- **对本轮的条件**：单独替换正则在结构上可接入，裁剪、mask 和高分辨率阶段属于其他机制。原文过滤输入会改变数据组成，不能据此自行删掉本轮图像。CT/MRI 的解剖中心先验也不能直接当作偏心血细胞的先验。
- **代码与精读**：[公开权重](https://huggingface.co/raidium/curia-2)；本次未核到完整训练源码。精读 §2、表2和结论。

### L3. [Data Density Scaling Laws for Image Self-Distillation](https://arxiv.org/abs/2610.19013) · arXiv 2026

- **动机**：固定算力下，增加独立图像与反复看较小图像池，哪种更有效？高度重复的遥感、驾驶或视频数据不一定遵循“独立图越多越好”。
- **完整核心方法**：这是训练数据规模研究，**不是局部特征密度加权损失**。设独立图数 \(U\)、总图像曝光 \(C\)、实际见过的独立图数 \(U_{\rm seen}=\min(C,U)\)、重复率 \(R=C/U_{\rm seen}\)，拟合：
  \[
  s=L-A/C^\alpha
    -D[\log(1+U_{\rm seen})]^\beta[\log(1+R)]^\gamma.
  \]
  另比较随机、层次、语义去重等子集构造。附录中的 DASSOT 改编按 DINOv2 聚类大小分配配额，再在簇内挑选较不相似的图像；这不是每步按特征密度给 loss 加权。
- **设置与消融**：七个领域，主体为 iBOT-B/16；8×H100、global batch 1600，约 10M–400M 次曝光。用较低预算拟合、高预算外推；kNN 与 logistic regression 分开评价。不同预算终点可能共享训练前缀，不等于全部独立重跑。
- **关键数字**：Maxar 随机保留约 1.5% 图像，在 200M 曝光时平均 kNN 比全池高 3.11 个百分点；ImageNet 在较高预算下更偏好较大图像池。新拟合式在 logistic regression 外推中只在部分领域占优。**作者报告，参考，未本地验证。**
- **作者局限**：单个训练种子；不能把内容变化与重复次数变化完全分开；S/L 和 DINOv2 补测只覆盖 Maxar；拟合系数不是普适定律。
- **对本轮的条件**：可借其“固定曝光预算区分数据量与重复率”的概念，不能直接导出血细胞稀有类采样器，也不能据此砍掉预训练池。论文不提供适合本轮直接替换的单项 loss。
- **代码与精读**：未确认公开完整实现。精读 §3–6、附录 B–E/K/M，特别看单种子与外推失败边界。

### L4. [EO-DINO: Self-Distillation with No Labels for Earth Observation](https://arxiv.org/abs/2612.18500) · Esri 技术报告 2026

- **动机**：不同遥感传感器的通道数与波长不同，固定 RGB patch embedding 无法统一处理；同时需要全局分类与细粒度空间特征。
- **完整核心方法**：共享 ViT-L/16 编码器，RGB 使用常规 patch embedding，多光谱使用波长条件 adapter，SAR 使用卷积 adapter；每步同一传感器，不要求跨传感器成对数据。保留两个全局与六个局部视图、DINO 和 iBOT，分离图像/patch 原型 head，教师使用 Sinkhorn：
  \[
  L=L_{\mathrm{DINO}}+1.5L_{\mathrm{MIM}}+0.03L_{\mathrm{SIGReg}}.
  \]
  SIGReg 作用于 CLS 的额外实值投影，分别计算全局与局部视图统计；不是直接对所有单位化 patch 强行拟合高斯。
- **设置与消融**：H100、有效 batch 约 170、约五百万 iterations；多模态预训练后冻结编码器，比较分类、分割与变化检测。密集任务使用 DPT/UPerNet 或多层特征，并非全都使用单层线性头。
- **关键数字**：匹配 RGB adapter 的正则对照中，三项分割平均分 KoLeo→SIGReg 为 79.62→81.79；18 项任务平均 rank 为 2.6。**作者报告，参考，未本地验证。** 多种子主要是冻结编码器后的下游训练，不能当作多次预训练。
- **作者边界**：不同任务并非全部领先；额外波段不保证持续改善。附录文本对齐实验没有相同容量、无文本监督的完整对照。few-shot 定位设置的支持样本与评估图像访问方式，也不能直接称为完全独立的零样本测试。
- **对本轮的条件**：RGB 下正则替代可独立实现，多传感器 adapter 与血细胞任务无直接对应；原文没有 DINOv2-S 的短续训证据。可借“输入内容相近、其他信号不同”的诊断思路，但不能把遥感波段变化直接称作染色变化。
- **代码与精读**：本次未确认公开完整训练实现。精读 §4.6、§5.2、正则消融、附录 A/C；文本对齐部分不属于本轮纯视觉候选。

### L5. [Who Needs Labels? Adapting Vision Foundation Models With the Metadata You Already Have／FINO](https://arxiv.org/abs/2606.05107) · Meta FAIR 技术报告 2026

- **动机**：科学数据有实验批次、抗体、时间、采集地点等元数据；有些是生物学信号，有些是干扰，还有些与目标纠缠。全部压掉或全部保留都可能出错。
- **完整核心方法**：
  \[
  L=L_{\mathrm{DINO}}+L_{\mathrm{iBOT}}
    +\lambda_{\mathrm{SIGReg}}L_{\mathrm{SIGReg}}
    +\sum_t\lambda_tL_{\mathrm{meta}}^{(t)}.
  \]
  离散元数据通过教师 EMA 更新的类别原型，以 cosine InfoNCE 对齐；连续元数据通过 MLP 回归。需保留的因素正常反传，需抑制的因素在编码器侧反转梯度；预测 head 仍正常学习。多分支用 EMA 梯度范数平衡。SIGReg 放在 DINO MLP 的 **L2 归一化之前的瓶颈**。
- **续训实现细节**：初始化公开 DINOv3-L 骨干，所有 head 随机初始化。先冻结 transformer、训练 patch embedding 与 head，再解冻并 warmup；iWildCam 是例外，长时间适配会损坏已有表示，使用不同短调度。不能把这些稳定化条件省略后声称照搬原法。
- **设置与消融**：HPA、FMoW、iWildCam、MIMIC-CXR，并做跨数据集迁移。最终因素符号及 checkpoint 使用验证数据确定。HPA 主实验分辨率较高，另有低分辨率消融；完整适配重复数与单次消融不同。
- **关键数字**：HPA 低分辨率完整方案 54.7±0.7，去元数据 53.0，SIGReg 换 KoLeo 53.8，两者都去 51.9。完整方案有多次适配重复，消融并非全部同样重复。**作者报告，参考，未本地验证。**
- **作者局限与失败**：元数据可能放大敏感属性偏见；HPA 的 cell line 与抗体纠缠，鼓励或抑制 cell line 都会伤害性能，最终 HPA 配方只鼓励 antibody，**不是直接抑制 cell line**。
- **对本轮的条件**：支持已有基础模型适配，但需要可靠元数据及其作用判断。没有元数据时只借用 SIGReg 属于简化变体，不应署名为完整 FINO；医院、设备与细胞类别纠缠时也不能先验反转其梯度。没有单卡 3090、4,000 步的直接证据。
- **代码与精读**：[官方 FINO 分支](https://github.com/facebookresearch/dinov3/tree/FINO)。精读 §3、§4.2–4.3、附录 A.4–A.6，尤其元数据失败案例与 head 初始化。

### L6. [Franca: Nested Matryoshka Clustering for Scalable Visual Representation Learning](https://openaccess.thecvf.com/content/CVPR2026/html/Venkataramanan_Franca_Nested_Matryoshka_Clustering_for_Scalable_Visual_Representation_Learning_CVPR_2026_paper.html) · CVPR 2026

- **动机**：一个大码本未必能同时表达粗语义与细结构；patch 表征还可能依赖绝对坐标，而非图像内容。
- **完整核心方法分三项**：
  1. **嵌套聚类**：骨干不变，在 \(d,d/2,\ldots,d/16\) 等嵌套特征子空间接对应预测分支，较小分支使用较少原型，等权相加各分支 DINO/iBOT 损失。仍采用 Sinkhorn 平衡，**不是非均匀长尾先验**。
  2. **CyclicMask**：构造连续可见区域后做循环位移，改变可见 patch 的空间分布。
  3. **RASA**：预训练完成后冻结骨干，用 sigmoid 线性头预测坐标；对预测头两个方向正交化为 \(u_r,u_c\)，反复去掉位置子空间：
     \[
     z'=z-(z^\top u_r)u_r-(z^\top u_c)u_c.
     \]
     这是后处理，不是新增预训练目标。
- **设置与消融**：B 在 ImageNet-21K，L/G 在 LAION-600M，主体从头训练约 625k steps。B/L 另有高分辨率阶段，数据混合包含若干下游训练集；G 跳过高分辨率阶段，但 RASA 仍使用 VOC 图像。下游多种子不等于预训练多种子。
- **关键数字**：匹配 IN21K、无高分辨率后续阶段的 B：kNN 77.0→77.5、linear 81.2→82.0、ADE in-context 30.0→31.6。完整 B 的 RASA 消融中，VOC in-context 76.2→76.7，而线性分割没有相同幅度收益。**作者报告，参考，未本地验证。**
- **作者边界**：组件需要分开归因；RASA 收益随数据规模、学习率与迭代数饱和。补充材料的分割分辨率、多尺度和训练头协议与本轮不同，不能直接横比绝对数值。去除线性可预测坐标，不等于证明语义完全不受影响。
- **对本轮的条件**：多粒度 head、CyclicMask 可分别接入，但完整 Franca 同时改了多个机制。RASA 可用于已有模型的位置诊断，却不能混入“新预训练方法”结果。原文无 S/14 短续训证据。
- **代码与精读**：作者声明开放数据、代码和权重；本次未核到可直接复用的训练仓库地址。已补读官方独立 supplement；精读 §2、表2、补充材料 B、D.8。

### L7. [Growing to See: Efficient Pretraining of Self-Supervised Vision Transformers](https://arxiv.org/abs/2610.16817) · Helmholtz/Google 技术报告 2026

- **动机**：前期浅网络能否减少训练成本，并改变局部到全局的信息处理过程？
- **完整核心方法**：从浅网络开始，分阶段复制并插入 transformer blocks。比较末端 stacking、中部成组插入 MIDAS、精确中部插入 LIDAS；阶段长度满足类似 \(\Delta_i\propto i^\alpha\) 的调度。同步处理优化器状态；DINO 在线教师在扩展时重设为扩展后的学生，再继续 EMA。固定教师蒸馏的教师则不随学生增长。
- **设置与消融**：MAE 与 DINOv3 风格模型，从头训练至 L/H。DINO 主实验约 125k steps；附录明确使用 RoPE，但禁用 registers 和 Gram，不能当成完整官方 DINOv3 配方。逐层评估结合 attention、CKA 和 block skip。
- **关键数字**：DINO-L baseline→LIDAS 的 ImageNet linear 为 83.40→83.73，ADE 为 44.70→45.77，使用约 86.1% FLOPs。**作者报告，参考，未本地验证。** 三个种子主要对应下游评估。
- **作者边界**：不同插层方式和任务收益不同，部分调度失败；固定教师蒸馏中 dense 改善可以伴随分类略降。没有证据支持“任意已有模型裁浅后再长回去都无损”。
- **对本轮的条件**：它改变架构训练路径，不是现成 12 层 DINOv2-S 上的一项 loss 补丁。直接从完整骨干续训不具备原法的前期省算力来源。更直接相关的是其逐层诊断定义。
- **代码与精读**：未确认公开完整实现。精读 §3–4、附录 A.1–A.2/B.2。attention entropy/distance 必须说明 patch 行归一化方式；CLS 与 patch 的注意力质量使用原始 attention，不能混算。

### L8. [Poincar3: Emergent Multi-View Geometry Through Self-Distillation](https://arxiv.org/abs/2609.39227) · arXiv 2026

- **动机**：只用单图增强，难以产生稳定的跨视图几何；让教师比学生看到更多真实视角，能否以无几何标签方式传递场景结构？
- **完整核心方法**：ViT-L 图像编码器接多视图 transformer decoder。学生看到 \(M\) 帧，教师看到同场景 \(M+T\) 帧；额外帧仅提供上下文，不直接进入监督项。共享可见帧上使用 masked patch CE、逐帧 global CE 和 KoLeo，教师 EMA、Sinkhorn。**不是 Poincaré 双曲空间正则。**
- **设置与消融**：从头训练约 400k steps，学生 2–24 视图、教师额外 0–12 视图，256 分辨率，8×H200 约三天；没有常规 global/local crop。附录按每卡帧预算组 batch，不能把帧数当独立图像 batch。
- **关键数字**：同预算 ScanNet 对应实验中，多视图 DINO 49.7，去 local iBOT 后 55.7，加 global 后 66.7，再给教师额外视图 70.2；扩大训练后另有更高结果。**作者报告，参考，未本地验证。**
- **作者局限**：偏重几何可能牺牲语义；对 EMA、weight decay、batch/LR 较敏感；帧选择仍含手工设计。未见主训练多种子证据。
- **对本轮的条件**：不需要相机位姿或 3D 标签，**但需要真实同场景多视角序列**。独立血细胞图的两个颜色/裁剪增强不能冒充这些视角；完整 decoder 也增加显著成本。因此没有现成的本轮单机制移植。
- **代码与精读**：[官方代码](https://github.com/davnords/poincar3)。精读 §3、§5、附录 D，特别是额外教师帧与动态帧预算。

### L9. [ReCoCo: From Patches to Compositions for Visual Representation Learning](https://arxiv.org/abs/2611.24806) · arXiv 2026

- **动机**：跨 crop 强制 patch 一一对应容易受尺度、裁剪和网格错位影响；两个视图共享区域的“内容组成”可以一致，而不要求每个 patch 对齐。
- **完整核心方法**：根据 crop/flip 参数求两视图在原图中的重叠区域，只选空间足迹完全落入其中的 patch。分别先求每个 patch 的原型概率，再平均：
  \[
  h_{v,o}=\frac{1}{|P_{v,o}|}\sum_{p\in P_{v,o}}q_{v,p},\qquad
  L_{\rm region}=H(\operatorname{sg}(h_{t,o}),h_{s,o}).
  \]
  global–global 与 global–local 分别平均后等权合并；空重叠 pair 跳过，分母按有效 pair 重算：
  \[
  L=L_{\rm cls}+L_{\rm patch}+0.4L_{\rm region}.
  \]
  **不是平均 feature 后再 softmax，也不要求重叠区只有一种语义。**
- **续训设置与消融**：从公开 iBOT-S/B/L 继续训练，分别约 200/100/40 epochs；S 使用 batch 256、两张 224 全局图和十张 96 局部图。继承学生、教师、head 和 centers，重置 optimizer；S 骨干 LR 为 \(10^{-5}\)。有相同额外 epochs 的 iBOT 对照；主要续训各为单次运行。
- **关键数字**：S 的等预算 iBOT 续训→ReCoCo，VOC kNN 51.0→64.3、linear 59.3→68.8；ImageNet kNN 74.8→75.1。**作者报告，参考，未本地验证。**
- **作者局限与失败**：区域直方图一致不保证内部空间排列；SPair 对应 PCK 29.6→26.7，深度变化很小。平均概率优于平均 feature；增加更强 patch 监督并非总有利。
- **对本轮的条件**：可以保持骨干并添加区域损失，但必须保存几何参数、处理 patch footprint 和有效分母。原文是 iBOT-S/16，不是 DINOv2-S/14；公开骨干没有原训练 head 时，也不能声称完全继承原法状态。区域项只比较 patch 分布，**不要求像 CODI 那样把 CLS 与 patch 输出直接混合**。
- **代码与精读**：未确认公开完整实现。精读 §3、§4.3、附录 B.1/B.3/C；它提供了本地论文中较清楚的续训公平对照。

### L10. [Scalable Patch-Level Self-Supervised Learning／JEM](https://arxiv.org/abs/2610.10013) · Meta FAIR 技术报告 2026

- **动机**：能否以统一的 patch 级跨视图学习，兼顾语义与空间结构，而不依赖独立 CLS 目标及复杂后续阶段？
- **完整核心方法**：使用有重叠的共同 patch 网格，对齐教师与学生的跨视图 patch 分布，**visible 与 masked patch 都监督**。防坍缩项包含：
  \[
  R_{\rm global}=-\left[H(\bar q)-\mathbb E H(q)\right].
  \]
  空间结构项通过可学习 MLP，把学生末层 patch 的相似度结构对齐到教师较早层/中层的 Gram：
  \[
  R_{\rm struct}\sim
  \mathbb E_{k,i\ne j}
  [\cos(g_k(r_i),g_k(r_j))-\cos(h^t_{k,i},h^t_{k,j})]^2.
  \]
  这与固定旧 checkpoint 的 Gram anchoring 不同。全程 patch-only，不使用 CLS；仍有原型分布与边际均匀性倾向。
- **设置与消融**：DINOv3/RoPE 风格骨干，L/g/7B，从头训练；主体 batch 3072、约 500k steps，小数据消融另有较短配方。跨视图 masking 与教师多层目标均属方法组成。
- **关键数字**：L 消融去 visible alignment，ADE 48.1→28.1；去全局防坍缩项出现严重崩溃。L 上去结构项 48.1→48.0，收益远小于较大模型长期训练。IN1K 对照中分类 82.8 对 DINOv2 83.8，ADE 46.4 对 45.7。**作者报告，参考，未本地验证。**
- **作者边界**：语义分类与 dense 仍存在取舍；小模型结构正则收益并不自动大。去 EMA 的消融同时修改了其他正则超参，不能概括为直接删 EMA 无损。未见本轮条件或长尾实证。
- **对本轮的条件**：完整 JEM 同时改变 CLS、视图、对齐、mask 和正则，不是干净的单机制 DINOv2 续训。多层教师特征、patch 关系矩阵与新增 MLP 也有额外成本；无本地显存保证。
- **代码与精读**：未确认公开完整训练实现。精读方法、组件消融、附录 A.3，尤其 visible token 与去 EMA 的控制条件。

### L11. [Soft Equivariance Regularization for Invariant Self-Supervised Learning／SER](https://iclr.cc/virtual/2026/poster/10009275) · ICLR 2026

- **动机**：在同一末层同时要求“不变”和“随几何变换对应变化”可能互相牵制；中层仍保有空间网格，更适合约束等变。
- **完整核心方法**：把编码器拆为中层空间表示与后续不变性部分，**CLS 延后插入**。batch 分成常规视图和等变视图；等变部分不裁剪，保留 photometric 增强，使用旋转、翻转、无裁剪缩放。已知相对变换 \(g=g_2g_1^{-1}\)，通过网格置换/重采样实现：
  \[
  L=L_{\rm inv}(b_1)+L_{\rm inv}(b_2)
    +\lambda L_{\rm patch\text{-}contrast}
       (\rho_g f_{\rm mid}(x_1),f_{\rm mid}(x_2)).
  \]
  有 patch MLP 投影头，负样本来自其他图像。“无 transformation head”指不学习预测变换参数，**不是没有新增投影头或架构修改**。
- **设置与消融**：ViT-S/16、ImageNet-1K、100 epochs、batch 2048，报告三种子结果；主要以 MoCo-v3 展开，也接 DINO/Barlow Twins。消融包括层位置、CLS 插入位置、batch 分配与损失权重。
- **关键数字**：DINO linear 67.37→67.63；MoCo-v3 为 68.44→69.28，但仅改视图等因素、\(\lambda=0\) 的控制已达 68.82。**作者报告，参考，未本地验证。** 不能将全部差值归因于等变损失。
- **作者边界**：中层位置与 CLS 插入点影响结果；对颜色仍按基础 photometric 流程处理，没有定义染色变化在 feature 空间中的群作用。
- **对本轮的条件**：已有 DINOv2 骨干延后 CLS 会改变前向行为，不能叫“仅加一项 loss”。原文支持几何等变，不支持直接声称已经实现染色不变/等变解耦；没有 4,000 步领域续训证据。
- **代码与精读**：[官方代码](https://github.com/aitrics-chris/SER)。精读 §3、表5、附录 A.2，先看零损失控制再判断机制贡献。

### L12. [The Locality Trade-off in Masked Patch Self-Distillation](https://arxiv.org/abs/2610.33223) · NeurIPS 2026

- **动机**：分割分数提高，不表示颜色、纹理和精确位置都保留得更好。“局部信息”需要拆开测量。
- **完整核心方法：两个冻结探针**：
  1. **外观线性可读性**：从 patch feature 用 ridge 预测 RGB 均值/直方图、HOG、DCT、LBP、raw-patch PCA 等描述子；训练与验证图像分离，标准化及 PCA 只拟合训练侧。逐维计算 \(R^2\) 后平均。
  2. **局部到全局对应**：已知 crop 来自哪张原图，以 patch cosine 相似度检索对应区域，报告区域命中、IoU 与已知 crop 尺寸条件下的几何定位。
  
  另比较不同 Gram anchor；本文主要是诊断研究，**不是一个新的预训练 loss**。
- **设置与消融**：ImageNet-1K、S/B/L/H、匹配条件下 DINO 与 DINO+iBOT，约 300 epochs。对应探针使用固定图像与 crop，单次预训练和 query 采样。开启 iBOT 时也开启学生 masking，不能把差异全部单独归因于 patch CE。
- **作者报告的核心结果**：S/B 中加入 iBOT 后，对应能力下降而外观可读性大体保留；L/H 中对应改善，但深层颜色与纹理线性可读性下降。Gram 对两项能力的收益也可以分离。**作者报告，参考，未本地验证。**
- **作者局限**：线性难读不等于信息消失；区域命中不是精确点对应；定位使用已知 crop 尺寸。不同模型尺度还伴随 drop-path、batch 等差异。光流部分有同视频拟合与评价，不能当作独立泛化证据。
- **对本轮的条件**：这两类探针可用于已有冻结模型，无需预训练新骨干；但血细胞描述子与 crop 条件需要明确定义。它不能直接回答“颜色不敏感是否有利”，还需结合真实任务表现。
- **代码与精读**：[代码入口](https://github.com/winci-ai/jea)。精读 §4–5、附录 F/G/I，尤其指标到底测了什么。

### L13. [Vision Pretraining for Dense Spatial Perception／LingBot-Vision](https://arxiv.org/abs/2607.05247) · 技术报告 2026

- **动机**：语义不变性目标可能弱化轮廓与几何不连续处；以边界为自监督目标能否改善空间表征？
- **完整核心方法**：在线生成边界场，包括距离、方向和亚 patch 几何参数；使用离散 soft targets、周期角度距离和 categorical CE。目标生成包含固定角点模块、线段投票、端点及 a-contrario 显著性筛选，不能简化为普通边缘阈值。学生 mask 包含边界 token 与随机 token：
  \[
  L=L_{\rm DINO}+\lambda_iL_{\rm iBOT}
    +\lambda_bL_{\rm boundary}+0.1L_{\rm KoLeo}.
  \]
  iBOT 仍监督 masked token，边界 token 额外接受几何监督，不是语义/几何两个互斥分支。
- **设置与消融**：ImageNet-1K ViT-L 概念验证；大模型在自建大图像库从头训练，后接 Gram 与高分辨率阶段。发布的 S/B/L 来自大教师蒸馏，不等于这些尺寸都以同样短配方独立预训练。未见主训练多种子证据。
- **关键数字**：IN1K-L 消融中，baseline→完整方法的 kNN 81.6→82.4，NYU \(\delta_1\) 81.4→84.9、RMSE 0.474→0.440。只强制 mask 边界、不给几何目标，并没有相同收益；连续回归版本出现崩溃。**作者报告，参考，未本地验证。**
- **作者边界**：大教师分类仍落后部分语义模型；小学生在部分 dense 任务有明显短板。论文没有血细胞边界目标有效性的直接证据，也没有证明边界目标可替代 Gram——完整配方仍用了 Gram。
- **对本轮的条件**：需要额外边界目标生成、预测 head 和密集计算；原实现还有 GPU 优化。只新增边界 mask 不是作者方法。自然场景角点/线段模块在核、胞质和颗粒上的适用性未验证，不能承诺一夜完成完整移植。
- **代码与精读**：[官方代码](https://github.com/robbyant/lingbot-vision)。精读 §3–4、组件消融、附录 A/B；评估部分注意 patch 网格对齐与学生蒸馏来源。

## 外部关键论文卡片（10 篇）

### E1. [Simplifying DINO via Coding Rate Regularization／SimDINO、SimDINOv2](https://arxiv.org/abs/2502.10385) · ICML 2025

- **动机与方法**：用特征对齐与显式编码率防坍缩，替代大原型分类层及其分布平衡。**保留低维 MLP**，主要实验瓶颈输出为 256，随后 L2 归一化；去掉高维原型层、softmax/centering/Sinkhorn 等。SimDINOv2 在 CLS 对齐之外增加 masked patch 对齐。核心可写为：
  \[
  L=L_{\rm align}^{cls}+L_{\rm align}^{patch}
    -\gamma R_\epsilon(Z),\quad
  R_\epsilon(Z)=\tfrac12\log\det
    \left(I+\frac d{\epsilon^2}\Gamma_Z\right).
  \]
  总体常数与各项平均方式须按原式/实现核对。
- **容易误实现的地方**：正文称 covariance，但伪代码实际采用 \(Z^\top Z/B\)，没有显式减均值；不能默默换成中心化协方差。编码率主要作用于投影后的全局表示，不直接保证 raw patch feature 满秩。Algorithm 2 的 patch 配对是简化示意，不能把不同 crop/分辨率的 token 直接广播配对；本次未审官方实现的具体坐标及 reduction。
- **设置与关键数字**：ImageNet-1K 从头训练 100 epochs。B/16 的 ADE linear：DINOv2 32.5、SimDINOv2 36.9；DAVIS 53.2→60.9。**作者报告，参考，未本地验证。**
- **小 batch、长尾与续训核实**：附录 batch 256/512/1024 的小批次表属于 **SimDINO**，不是 SimDINOv2。COCO 小数据实验也不等于显式长尾实验。没找到 DINOv2-S/14 血细胞 4,000 步续训、尾类召回或稀有细胞保护的原文证据。
- **作者边界与公平性**：编码率系数有启发式依赖；部分配置同时修改 LayerScale、EMA 等参数，不能声称所有收益都来自唯一 loss 改动。无 EMA 的 SimDINO 虽未完全坍缩，但性能明显下降。
- **本轮条件**：无需大原型层，矩阵统计在低维瓶颈上可实现；仍依赖有效 batch 和统计估计。已有 DINOv2 的 LayerScale、head 初始化与短调度不能直接照搬从头训练配置。没有本地显存/稳定性保证。
- **代码与精读**：[官方代码](https://github.com/RobinWu218/SimDINO)。精读 §2–3、表3、算法2、附录 D–F。

### E2. [T-REGS: Minimum Spanning Tree Regularization for Self-Supervised Learning](https://openreview.net/forum?id=jvObbvshjE) · NeurIPS 2025 spotlight

- **动机与方法**：通过批内特征最小生成树总长度，避免表示挤在少数方向。分别对两视图计算：
  \[
  L_E=-\frac1B\sum_{(i,j)\in MST(Z)}\|z_i-z_j\|_2,\qquad
  L_S=\frac1B\sum_i(\|z_i\|_2-1)^2.
  \]
  与基础 SSL 或跨视图 MSE 组合。没有 KoLeo 的负对数最近邻距离；但 MST 拓扑选择仍不连续，不能说完全消除了所有数值问题。
- **设置与消融**：主要 ResNet18/50、CIFAR/ImageNet，主实验使用固定种子；另有 CIFAR 五种子敏感性。ImageNet batch 512、约 100 epochs；比较 BYOL、Barlow Twins 等，不是 DINOv2。
- **关键数字**：ImageNet BYOL 66.5→67.2、Barlow Twins 67.7→67.8。**作者报告，参考，未本地验证。**
- **作者边界**：理论和实证仍以防维度坍缩、促进均匀性为目标；**不是已经消除长尾偏置**。原文没有 DINO 血细胞短续训证据。
- **本轮条件**：可增加到低维投影上，但要计算成对距离/MST，并处理分布式批统计；作者使用 torchph/Gudhi。其 H100 耗时不构成 3090 保证。
- **代码与精读**：论文给出[项目入口](https://jumdc.github.io/tregs)，本次访问返回 404，未确认可用完整训练仓库。精读 §3–5、附录 C/E。

### E3. [LeJEPA: Provable and Scalable Self-Supervised Learning Without the Heuristics](https://arxiv.org/abs/2511.08544) · Meta FAIR/Brown/NYU 技术报告 2025

- **动机与方法**：用可计算的分布匹配防止坍缩。SIGReg 对随机单位方向 \(a\) 上的一维投影比较经验特征函数与标准高斯：
  \[
  \hat\phi_a(t)=B^{-1}\sum_j e^{it a^\top z_j},\qquad
  L_{\rm SIGReg}\sim
  \mathbb E_a\int
  |\hat\phi_a(t)-e^{-t^2/2}|^2w(t)\,dt.
  \]
  随机方向逐步重采样，积分用数值求积。完整 LeJEPA 再用各视图到同图全局视图均值的 MSE，不需要 EMA 教师。
- **实现口径**：原始算法中的统计量含 batch 大小缩放；不同后续论文的 sum/mean、视图合并和归一化可能不同，不能直接比较 \(\lambda\)。作用对象应是未做单位球归一化的实值投影；单位球特征不能同时服从标准高斯。
- **设置与消融**：ImageNet、多类骨干以及小规模领域数据；主流大模型比较为 100 epochs，小领域从头预训练使用更长 epochs。研究切片数、积分节点、batch 等；有小 batch 验证，但不是本轮 DINOv2 续训。
- **关键数字与边界**：作者报告小规模领域从头训练能够超过选定通用模型；这些结果是原文数据与协议下的比较，**参考，未本地验证**。高斯最优性依赖其任务及理论假设，不等于所有医学诊断特征都应被高斯化，也未证明尾类召回必然提升。
- **本轮条件**：DINO/iBOT 保持不变、KoLeo 换 SIGReg，属于正则替代；**不等于完整 LeJEPA**。FINO 与 EO-DINO 提供了这种组合的领域证据，仍没有本轮 4,000 步保证。
- **代码与精读**：[论文代码入口](https://github.com/rbalestr-lab/lejepa)，访问时重定向至维护仓库。精读 §4–6、算法1–2，核清统计尺度与应用位置。

### E4. [The Hidden Uniform Cluster Prior in Self-Supervised Learning](https://arxiv.org/abs/2210.07277) · ICLR 2023

- **动机与方法**：若数据真实语义分布不均衡，某些 SSL 的均匀特征/聚类先验可能与之冲突。PMSN 把 MSN 的边际熵项换成指定先验：
  \[
  L=\mathbb E H(q_t,q_s)+\lambda KL(\bar p\|p_{\rm prior}),
  \quad p_{{\rm prior},k}\propto k^{-\tau}.
  \]
  既展示真实类别先验的 oracle 对照，也展示幂律先验。**原型不必一一等于真实语义类别**，不能把所有原型等分直接解释为细胞类别等分。
- **设置与消融**：控制 batch 内类别组成，以及 iNaturalist 自然长尾预训练；后者使用 ViT-S/16、batch 4096、300 epochs。保持单图边际采样分布不变、只改变 batch 组成的实验，有助于区分“总体长尾”和“批内相关性”。未见主要结果的充分预训练多种子证据。
- **关键数字**：iNat 预训练使用幂律先验，iNat transfer 29.1→30.1；但 ImageNet 预训练换幂律后，同项 transfer 41.9→22.0。**作者报告，参考，未本地验证。** 这是不能忽略的反例。
- **作者局限**：作者明确说这是先验问题的展示，未宣称解决所有不平衡预训练；真实先验可能未知，错误先验会伤害性能。
- **本轮条件**：非均匀边际在机制上可表达，但映射到 DINO 的大量过聚类原型并无现成答案。没有可直接抄用的无标签血细胞先验，也没有 4,000 步 DINOv2 实证。
- **代码与精读**：基于[官方 MSN](https://github.com/facebookresearch/msn)；本次未确认独立 PMSN 完整发布。精读 §3–5、附录 E。

### E5. [Progressive Partial Optimal Transport for Deep Clustering／P²OT](https://arxiv.org/abs/2401.09266) · ICLR 2024

- **动机与方法**：不平衡数据上，硬性均匀分配会产生错误伪标签；早期强制所有样本都参与又会放大噪声。核心为：
  \[
  \min_Q\langle Q,-\log P\rangle+
  \lambda KL(Q^\top\mathbf1\|(\rho/K)\mathbf1),
  \]
  满足每行质量上限及总分配质量 \(\rho\)，逐渐增大 \(\rho\)。引入虚拟簇吸收未分配质量，用矩阵缩放求解。
  **仍保留软均匀 KL 先验，只是放松硬约束；选择通过权重完成，不是删除原始图像。**
- **设置与续训事实**：使用 DINO 预训练 ViT-B/16，**只微调最后一个 block 与聚类头**，50 epochs、batch 512，另用历史预测 queue 稳定 mini-batch OT。聚类数按真值类别数给定。CIFAR-LT、ImageNet-R、iNat 子集，三次运行；头/模型选择使用训练 loss。
- **关键数字**：表2 iNature500 上硬 OT、UOT、P²OT 的聚类 ACC 分别为 24.1、26.7、32.2。部分 Head 类表现下降，收益并非所有类一致。**作者报告，参考，未本地验证。**
- **作者局限**：\(\rho\) 的增长不一定应到 1；当前固定增长函数可能不最优，作者将自适应调度列为未来工作。
- **本轮条件**：这是较直接的 DINO 初始化不平衡聚类证据，但不能等同全骨干自监督领域续训。已知语义类别数、聚类 head 与 DINO 大原型码本不同；稀有细胞低置信时可能较晚获得权重，这一点未获血细胞实证。
- **代码与精读**：[官方代码](https://github.com/rhfeiyang/PPOT)。精读 §4–5、算法1、附录 F.1，特别看实际更新哪些参数。

### E6. [DUEL](https://doi.org/10.1609/aaai.v38i10.29040) · AAAI 2024

- **动机与方法**：对比学习的记忆库可能被高频、语义冗余样本占满。计算样本相对 memory 的独特性，优先替换最冗余条目；新样本逐个入库。理论部分通过相似度得到独特性，实际附录伪代码使用 cosine 的仿射分数，不能把理论表达与实现核函数混为一谈。
- **重要定义**：“duplicate elimination”主要指记忆库中的**语义冗余**，不是从原始数据盘上删近重复图像。方法接入 MoCo/SimCLR，以 memory 参与负样本学习。
- **设置与资源**：ResNet50、人工不平衡 CIFAR/STL 与 ImageNet-LT，三次运行；常见 queue 2048、batch 256。ImageNet-LT 使用低分辨率输入。附录有 3090 Ti 资源实测，但不是 ViT 血细胞配置。
- **关键数字**：CIFAR 主导类概率 0.75 时，MoCo→D-MoCo 为 70.12±1.40→77.99±1.71。3090 Ti、CIFAR、160k steps 下 MoCo 与 D-MoCo 约 9.37/10.99 小时。**作者报告，参考，未本地验证。**
- **作者局限**：记忆替换策略是近似策略，额外计算不为零；并不保证全局最优的数据分布。部分极高下游数字的评价口径不能直接外推到本轮。
- **本轮条件**：DINO 没有原方法所需的负样本 queue；仅外挂 memory 不会改变 DINO loss。改为采样或新损失属于新的适配，需要明确区别，不能称原法直接插件。原资源表不能据此承诺本轮一夜跑完。
- **代码与精读**：未确认官方训练仓库。精读方法、附录 D–F，尤其 Algorithm 4 和资源表。

### E7. [Exploring Structural Degradation in Dense Representations for Self-supervised Learning／DSE](https://arxiv.org/abs/2510.17299) · NeurIPS 2025

- **动机与方法**：全局分类继续改善时，dense 表征可能退化。DSE 合并伪簇的类间/类内结构与有效秩：
  \[
  DSE=M_{\rm inter}-M_{\rm intra}
      +\lambda\exp[-\sum_i p_i\log p_i],
  \quad p_i=\sigma_i/\sum_j\sigma_j.
  \]
  此处是特征矩阵**奇异值**分布，不应默默换成协方差特征值。使用 k-means 伪簇；原文还提出 checkpoint 选择与 DSE 正则。
- **设置与消融**：16 种 SSL、四个分割数据集，评估采样 2048 张预训练图像；按不同 patch 分组计算。原实现的聚类数、分组和系数有特定定义，跨模型不能任意混尺度。预训练与指标耗时重复也不是一回事。
- **关键数字**：总体平均 Kendall \(\tau\) 约 0.57；但 **DINO 在 COCO/VOC/ADE 上约为 0.00/0.07/0.15，相关性很弱**。**作者报告，参考，未本地验证。**
- **作者局限**：理论主要围绕线性探针；遇到较大分布变化或后续微调时，估计可能失准。没有统一解释不同模型为何退化。
- **本轮条件**：可作冻结表示诊断参考，不能当成无需标签的可靠 DinoBloom 排行榜，也不能只凭秩判断好坏。若用于选 checkpoint，仍需遵守本轮 Dev/Test 隔离。
- **代码与精读**：[官方代码](https://github.com/EldercatSAM/SSL-Degradation)。精读方法、分模型相关性表、附录 D.4/G。

### E8. [CrIBo: Self-supervised Learning via Cross-image Object-level Bootstrapping](https://arxiv.org/abs/2310.07855) · ICLR 2024

- **动机与方法**：只让同图两视图一致，缺少跨图局部语义监督。联合两视图的 patch 语义与位置做聚类，聚合为对象/对象部分表示；建立对应的双 memory bank。跨图最近邻通过“跳到另一视图再找回来”的 cycle consistency 检查，合格匹配进入对象级自蒸馏。总目标合并 global、同图 object、跨图 object CE，教师 EMA。
- **设置与消融**：ViT-S/B，从头训练；COCO-S 的主要表格使用 300 epochs、batch 256，ImageNet S/B 约 800/400 epochs、batch 1024。队列规模、过聚类数、位置权重和 cycle 条件均有消融。附录一般训练描述与 COCO 表格应以具体实验行对齐，不能混用预算。
- **关键数字**：COCO 预训练 S 的冻结单层线性分割，VOC DINO 43.9→CrIBo 61.0。**作者报告，参考，未本地验证。** 其 decoder 训练与 ReCoCo 评测不同，不能横排两个数比较方法优劣。
- **作者局限**：只研究 ViT；没有探索更大数据/模型。强下游微调后方法差异可能缩小，不能据此判断预训练表示没有区别。未见主预训练充分多种子证据。
- **本轮条件**：不依赖文本与人工 mask，但增加聚类、对象聚合和双队列；没有短续训证据。血细胞形态相近的跨图邻居可能是假正样本，cycle 不能证明语义一定正确。
- **代码与精读**：[官方代码](https://github.com/tileb1/CrIBo)。精读 §3–4、附录 A/B/C.4。

### E9. [Similarity of Neural Network Representations Revisited](https://proceedings.mlr.press/v97/kornblith19a.html) · ICML 2019

- **动机与方法**：比较模型/层表示时，直接逐维相关或 CCA 在高维小样本条件下可能误导。对相同样本、相同顺序的中心化特征：
  \[
  CKA(X,Y)=
  \frac{\|X^\top Y\|_F^2}
  {\|X^\top X\|_F\|Y^\top Y\|_F}.
  \]
  对正交变换与整体缩放不敏感，但不对任意可逆线性变换不变。
- **实验设置与作者结果**：使用重复初始化 CNN、不同深度/宽度及 ResNet/Transformer，检查能否识别对应层，并用逐层线性分类辅助解释。作者展示深网络后半层表示高度重复与分类收益停滞可以同时出现。**作者报告，参考，未本地验证。** 此处不引用其绝对数值作为本轮预期。
- **局限与本轮条件**：CKA 测量表示结构相似，**不输出“好坏分”或颜色因果归因**。CLS 与 patch、不同空间分辨率必须先定义可比样本。冻结前向即可计算，无需新预训练，但样本量与聚合方式仍会影响结果。
- **代码与精读**：本次未核官方实现仓库。读 §2–3、§6 的 sanity check 和逐层诊断。

### E10. [WILDS: A Benchmark of in-the-Wild Distribution Shifts](https://arxiv.org/abs/2012.07421) · ICML 2021

- **动机与方法**：随机同分布测试不能替代真实医院、实验批次、地理或设备变化。按真实 domain 构造训练、验证与测试分布，区分 ID/OOD，明确模型选择访问哪些域。
- **医学设置**：Camelyon17 使用不同医院的病理 patch；三个医院训练、另一医院 OOD 验证、再一医院 OOD 测试。**ID 验证与训练可以来自相同 WSI**，因此不能把该项差距全解释为纯染色效应。论文同时讨论染色、采集及患者差异。
- **关键数字**：Camelyon17 的 ERM，ID validation 93.2±5.2，OOD test 70.3±6.4，十次重复。**作者报告，参考，未本地验证。** 两者不是仅改变染色、其他完全固定的配对对照。
- **作者局限**：少数 OOD 域不足以代表所有部署条件；验证域表现并不总能可靠预测另一测试域，种子波动也明显。鲁棒学习方法并非总优于 ERM。
- **本轮条件**：借其域隔离与验证原则，沿用已锁定协议。医院/设备可作为观测分层，不能直接当“染色标签”；其原文同 WSI 的 ID 验证做法不覆盖本轮更严格的母图/患者隔离。
- **代码与精读**：[官方代码](https://github.com/p-lambda/wilds)。读 §3–4、附录 E.2；不是一个可替换 DINO 目标的预训练变体。

## Q1–Q4：候选机制与迁移条件

以下按机制归并，供 Gemini 形成实验卡、研究员选择；不是新增或批准实验。前四项能够表达为较集中的目标修改，第五项有较强的额外假设。

| 机制类别 | 文献对应 | 与其他项的区别 | 原文续训证据 | 接入 DINOv2-S 的必要条件 |
|---|---|---|---|---|
| 编码率防坍缩 | SimDINOv2 | 去大原型目标，以低维对齐+logdet 约束 | 未找到本轮式续训证据 | 明确新 MLP、统计矩阵、mask 对应、head 初始化及短调度 |
| CLS 向 patch 传递语义 | CODI | 直接改变 patch 教师目标 | 有 DINOv2 较长续训对照 | CLS/patch 原型坐标共享；不能直接混两个独立 head |
| 区域组成一致性 | ReCoCo | 匹配重叠区域概率直方图，不做点对应 | 有 iBOT-S/B/L 续训与等预算控制 | 保存 crop/flip 几何，正确选择 patch，按有效 pair 归一 |
| 分布正则替代近邻排斥 | KoLeo→SIGReg | 保留 DINO/iBOT，仅改变防坍缩正则 | FINO 有基础模型适配；EO-DINO 有正则消融 | 在未 L2 归一化投影上计算；核清 batch、视图及统计尺度 |
| 放松均匀原型先验 | PMSN／P²OT | 改变边际分配假设，不等于更换一种距离排斥 | PMSN 主体从头训练；P²OT 只续训最后 block | 未知先验、原型与语义类别关系、OT queue 和分配调度均需明确 |

针对“长尾/高冗余”，目前证据支持的范围是：

- **SIGReg 与 T-REGS 是防坍缩/分布正则，不是稀有细胞保护已获证明的方法。** 去掉最近邻排斥，并不自动消除多数类主导。
- **SimDINOv2 的编码率也不能直接保证尾类召回。** 整体体积大或秩高，不表示少数类的局部结构一定保留。
- **PMSN/P²OT 直接讨论不平衡分配，但有先验、已知类别数或聚类训练条件。** 原型数量远大于语义类数时，不能逐项搬用语义类频率。
- **DUEL 有真实长尾实验，但它改变负样本记忆。** 接到无负样本 DINO 需要新的适配定义。
- **Data Density 不提供本轮的数据密度加权器。** 小图像池反复曝光的收益随领域改变，不能据此减少稀有样本或修改已锁定图像池。

静态成本上，CODI 主要增加目标混合，ReCoCo 增加区域索引与概率聚合；SIGReg 增加随机投影统计；SimDINOv2 增加低维矩阵统计；MST、OT queue、跨图聚类和边界场通常有更多额外计算。这些是运算结构比较，**不是显存实测或一夜完成的承诺**。

## Q5：冻结模型与染色诊断，文献能支持什么

### 1. 颜色响应、诊断信息与真实跨域表现需要分开解释

| 想知道什么 | 文献可借的读数 | 能说明什么 | 不能直接说明什么 |
|---|---|---|---|
| 同一细胞变色后模型是否改变 | 固定几何的配对颜色扰动；特征 cosine、预测翻转、类别 margin、任务分数随强度变化 | 对指定变换的敏感度 | 真实医院差距全部由染色造成 |
| 颜色/纹理是否仍可线性读出 | Locality 的 RGB/纹理 ridge probe | 外观的线性可访问程度 | \(R^2\) 低即颜色信息彻底消失 |
| 表征是否仍区分类别 | 冻结目标分类头、逐类 recall、Macro-F1 | 颜色稳定是否伴随任务信息保留 | 仅特征更稳定就更可靠 |
| 来源信息是否主导 | FINO 式目标标签 probe 与来源/设备 probe，结合类内分层 | 表示是否可读出来源及其与目标的关系 | 来源可预测就一定是有害捷径 |
| 真实跨设备/医院是否稳健 | WILDS 式独立域、独立验证和测试 | 实际联合分布变化下的泛化 | 单独隔离染色的因果作用 |

强不变性也可能来自常数输出或表征坍缩，因此颜色稳定性必须与类别可分性、真实跨域分数一起读。反过来，能解码颜色也不等于模型必然依赖颜色做错误决策。

### 2. 染色反事实的访问条件与边界

旧记录中的 [Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11)、[RandStainNA](https://arxiv.org/abs/2206.12694) 可复用，不重复基础卡：

- 光密度类方法通常从 \(OD=-\log((I+\epsilon)/(I_0+\epsilon))\) 出发，分解染色基底与浓度，再改变其中一部分。分解误差、饱和、背景与重建误差都会混入响应，不能默认只改染色、完全保持形态。
- H&E 的染色基底模型不能不经核实直接当作 Wright–Giemsa 血细胞的生物物理模型。基底统计可作为操作性描述，不能自动获得因果解释。
- LAB 等颜色统计扰动提供可控颜色变化，但不保证每次都保持诊断语义。
- R001 已核到 Stain Mix-Up 使用无标签目标域染色矩阵；这不符合本协议“Zero-shot 不接触目标域样本和统计量”的定义。供体、变换范围与预处理统计应来自获准训练/开发侧。
- 同图变换能隔离特定变换响应；真实跨域能测实际泛化。两者提供不同证据，不能互相替代。

### 3. 表征几何、空间结构与注意力读数

| 诊断对象 | 具体文献做法 | 解释边界 |
|---|---|---|
| 分类与 dense 是否分离 | 同时观察 CLS、mean patch、逐层 patch 的冻结读出；DSE/Locality | 单个分类榜或分割榜不能代表全部表征能力 |
| 有效秩与各向异性 | 奇异值谱、有效秩，区分 raw backbone 与投影 head | 秩下降不自动是 bug；高秩不自动有语义 |
| 续训改变了哪些层 | 配对同样本的逐层 CKA；Growing/CKA | 相似或变化幅度不是质量评分 |
| 局部外观与空间对应 | Locality 的外观 ridge 和 crop-to-image 对应 | 区域命中不等于精确点对应 |
| patch 是否主要编码绝对坐标 | Franca 的坐标线性预测、簇位置熵 | 位置可读不一定有害；RASA 后处理需与原模型分开记 |
| 低注意力区域是否容易错 | CODI 的 attention 分位与 patch 错误统计 | 相关性不是 attention 导致错误 |
| 注意力是否局部、分散或依赖 query | Growing 的归一化 attention entropy、距离、query-key NMI | entropy、距离和 NMI 各测不同性质 |
| 哪些 block 改变输出 | Growing 的 block skip 与输出变化 | 跳过 block 是干预，但不等于训练时该层无用 |

注意力计算要明确是否排除 CLS/register、是否对 patch attention 重新归一化。不同定义下的熵与距离不能混表。相似度热图、PCA 和 UMAP 可展示现象，不能单独作为分割、语义或捷径证据。

### 4. Bad case 的可读记录

文献支持把总体结果拆成可复核的样本与子群体，但切片需要固定定义：

- 类别及成熟阶段、患者/母图、采集设备、细胞大小、偏心/触边、背景占比、核/胞质/颗粒、重叠细胞，可对应不同错误来源；有真值的字段与算法推断的字段应分开标记。
- 并列原图、真值、预测及局部相似度，使用所有模型相同的样本编号和显示尺度；同时保留失败、成功和方向反转样本。
- 报告每个切片的样本分母与缺失项；低频类不能只展示几个好看的例子。
- 统计不确定性应按患者或母图等独立单位处理，不能把一张图的所有 patch 当成独立样本。
- 本轮日常方法选择沿用已锁定 Dev；Test 留给里程碑终评。诊断不能成为反复查看 Test 后改配方的通道。

## Gemini 已知的核实

以下存在性和基础方法复用 R001/R002 已核记录；除 SimDINOv2 外，不声称本轮重新精读了全部旧文。

| 已知论文 | 核实与需要保留的修正 |
|---|---|
| DinoBloom | ✓ 存在，MICCAI 2024。关闭 global–local loss；当前代码仍产生一个 local view，且数量影响分母。论文最佳步数区间不等于完整调度长度。 |
| RedDino | ✓ 存在，MICCAI 2025。去 local、去 KoLeo、改 centering；没有定量分割证据，也不能外推所有血细胞都应去 KoLeo。 |
| DINOv2 | ✓ 存在，TMLR 2024。骨干权重不自动包含可继承的训练 head/center。 |
| DINOv3 | ✓ 存在，Meta FAIR 2025 报告。Gram anchoring 保持 patch 关系；与 registers 处理的高范数 token 问题不同。 |
| SimDINOv2 | ✓ ICML 2025；本轮补核见 E1。小 batch 表属于 SimDINO；无显式长尾或本轮短续训实证。 |
| TIPSv2 | ✓ CVPR 2026。visible patch 监督有来源；head-only EMA 的完整方案依赖文本监督，不能整体称纯视觉 DINO 插件。 |
| NeCo | ✓ ICLR 2025。已有 DINOv2 密集后续训练卡，复用 R002，不重复归为本轮新发现。 |
| Virchow2 | ✓ 已有报告卡。KoLeo→KDE、裁剪与颜色策略有具体领域条件，不等于血细胞长尾已解决。 |
| SINDER | ✓ ECCV 2024 oral。修复已有模型的高范数/谱问题；主要规模与本轮 S 不同。 |
| Registers | ✓ ICLR 2024。训练加入 register 的证据，不等于给任意现成权重插 token 即可复现。 |
| CAPI | ✓ TMLR 2025。聚类目标解耦及 patch 分布问题已有卡，不与所有区域一致性方法混称。 |
| Why Prototypes Collapse | ✓ ICLR 2026。原型冗余与共同优化问题，不直接证明语义长尾或转移性能已解决。 |
| SIE | ✓ ICML 2023。颜色变换参数可读，不等于诊断性色彩必然保留。 |
| Asymmetry | ✓ CVPR 2022。增强非对称的来源，不提供血细胞最佳强度。 |
| SelfPatch | ✓ CVPR 2022。相似局部 patch 监督；错误局部正样本仍需区分。 |
| VICRegL | ✓ NeurIPS 2022。空间与特征匹配的局部学习，已有方法卡。 |
| UNI | ✓ Nature Medicine 2024。病理 DINOv2 配方不能视为现成短续训参数。 |
| Phikon-v2 | ✓ 已有方法和训练配置卡。需区分从头训练与通用模型续训。 |
| Hibou | ✓ 已有卡，包含 registers 与 RandStainNA；不是单项机制消融。 |
| RudolfV | ✓ 已有 DINOv2 领域续训和跨切片颜色处理卡，保留其供体访问条件。 |
| Prov-GigaPath | ✓ Nature 2024。tile 级 DINOv2 与 slide 级 LongNet 是不同阶段。 |
| Stain Mix-Up | ✓ MICCAI 2021。有目标域染色矩阵访问条件，不能直接套入本轮零目标访问协议。 |
| RandStainNA | ✓ MICCAI 2022。统计约束增强，不是颜色增强无害的证明。 |
| SADA | ✓ 存在，旧记录依据预印本；方法含染色处理与监督/特征对齐，不作为本轮新收录的纯 SSL 核心文献。 |
| HemaRAI 2026 | ✓ 存在；是 MICCAI 附属 workshop，不能当 MICCAI 主会。本轮硬门槛下仅复用旧记录核实，不列新核心卡。 |

旧记录中的 Kang 等 CVPR 2023 病理 SSL 消融也应保留：ColorJitter 与 RandomGrayscale 的消融方向不能混为一谈，现有证据不支持先验删除全部颜色增强。

## 跨领域

- **遥感的数据冗余**：Data Density 把问题表述为独立内容与重复曝光的预算分配；EO-DINO 则区分传感器输入变化与共享表示。它们没有给出血细胞稀有类的现成密度权重。
- **荧光显微与实验批次效应**：FINO 显示，技术因素可能与生物因素纠缠；“来源可预测”与“来源应该删除”是不同问题。
- **不平衡聚类与最优传输**：PMSN/P²OT 区分硬等分、软先验和部分分配；原型均匀性不等于真实语义类别均匀性。
- **拓扑与信息论防坍缩**：T-REGS、SimDINOv2、SIGReg 分别约束连接结构、编码体积与投影分布；它们都不能仅凭防坍缩目标推出尾类性能。
- **统计表示比较**：CKA、有效秩、外观 probe 与空间对应提供互补读数；没有一个单指标可以替代真实分类和分割评价。

## 同行的实验常规

- **续训对照**：ReCoCo 使用相同额外 epochs 的基础方法控制；CODI 同时比较续训与从头训练。新增机制应与“只是多训练了同样时间”分开。
- **冻结评估**：CrIBo、Locality、LingBot-Vision 区分冻结线性读出与端到端微调；头容量、层拼接、分辨率、多尺度和调参范围都会改变结果，不能跨协议横比绝对分数。
- **划分与选择**：WILDS 明确 ID/OOD 验证和测试访问；FINO 使用验证侧选择因素与 checkpoint。本轮执行以已锁定的母图/患者隔离和 Dev/Test 协议为准。
- **长尾指标**：P²OT 除整体聚类分数外报告 Head/Medium/Tail，存在头部下降；本轮分类主指标继续使用 Macro-F1、Balanced Accuracy 和逐类 recall，不能用整体 accuracy 掩盖稀有类。
- **重复的单位**：预训练种子、适配种子、下游头种子、few-shot 支持集种子分别记录。Curia-2、EO-DINO 等下游多次运行不能充当多次预训练；探索阶段沿用仓库允许的少种子口径，结论旁写明范围。

## 用过的检索词

- 本地：`DINO`、`SimDINO`、`density`、`stain`、`long-tail`，并读取 R001/R002 对应卡片。
- 密集特征：`DINOv2 DINOv3 dense representation pretraining`、`patch-level self-distillation`、`locality trade-off`、`cross-image object bootstrapping`、`regional composition consistency`、`dense spatial perception`、`structural degradation`。
- 长尾与正则：`long-tailed self-supervised learning`、`uniform cluster prior`、`Sinkhorn equipartition bias`、`unbalanced partial optimal transport clustering`、`KoLeo replacement`、`coding rate regularization`、`minimum spanning tree regularization`、`SIGReg`、`data redundancy memory`。
- 医学与颜色：`blood cell foundation model acquisition shift`、`stain invariance probe`、`stain augmentation ablation`、`metadata batch effect biological signal`、`counterfactual stain transfer`。
- 诊断：`local appearance decodability`、`patch correspondence`、`CKA representation similarity`、`effective rank dense features`、`attention entropy distance`、`absolute position bias`、`hospital distribution shift`。
- 离线题录既检索高档次标记，也补查不带 `--tier top` 的指定顶会题录；该参数筛的是 oral/spotlight 等展示档次，不能拿它替代全部顶会录用论文。

## 没查清的

1. **本轮预算可行性仍未实测**：没有任何所读论文完整覆盖本轮硬件、图像池、初始化、分辨率、有效 batch 与步数；不能报告预计峰值显存或保证一夜完成。
2. **部分完整代码未确认**：ReCoCo、JEM、Growing、EO-DINO 等未核到可直接复用的完整训练实现；T-REGS 论文项目入口本次返回 404。论文有公式不等于本地已有可运行配置。
3. **SimDINOv2 实现仍需源码审查**：本轮读了算法和消融，但未审官方 patch 坐标配对、loss reduction、分布式统计和数值精度实现；不能宣称已精确复现。
4. **染色不变/等变解耦仍有直接证据缺口**：SER 解决几何等变，SIE 的颜色参数可读性也不直接回答血细胞诊断颜色保留。没有找到满足本轮条件、同时证明真实染色稳健与稀有细胞语义保留的现成方案。
5. **CG-SSL 已定位但未取得可精读全文**：离线题录核到 [CG-SSL: Concept-Guided Self-Supervised Learning，NeurIPS 2025](https://neurips.cc/virtual/2025/poster/115445)，ReCoCo 也将其列为比较方法；本次官方页面访问失败，题名检索未返回可核全文，因此不据二手比较表补写其机制与训练卡。
6. **检索接口有漏返**：部分 `lab lit` 查询所有来源无响应或零命中，通用搜索也遇到访问限制；这些情况不表示论文不存在。已用原文 PDF、官方会议页和离线题录交叉补核，但不把本表声明为所有 2024–2026 相关论文的穷尽清单。