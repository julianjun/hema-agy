# R002 检索任务

## 这次检索要支撑什么决定
本轮要在约 10 万张 DinoBloom 同款血细胞数据上做真实的 **DINOv2-S 领域续训**，目标是解决 DinoBloom（域内与跨库 few-shot 分类很强，但跨库线性头掉分远低于 1-NN、且跨库 0-shot 分割垫底、强偏色下前景-背景反转）和 RedDino（跨库 0-shot 分割强，但白细胞分类明显偏弱）各自的短板，产出“分类保持或超越 DinoBloom + 分割/密集特征显著增强 + 跨染色更稳健”的血细胞基础模型预训练方法。

本次大规模检索需要支撑以下 4 个具体实验设计决定：
1. **颜色/染色预训练机制重设计**：结合 Beer-Lambert 光密度分解跨供体染色混合（如我们旧方案的 rank-2 经验 OD 分解与保留原色视图思路），如何在 DINOv2 续训中强迫模型拉近“同细胞不同染色”的视图，同时避免模型变成色盲（保留嗜酸/嗜碱颗粒、核-质相对染色差等诊断性色彩信息）？
2. **TIPSv2 的 iBOT++ 单点消融实现**：精准核实 TIPSv2 论文中 `iBOT++` 的数学定义、超参数和纯视觉 DINOv2 续训适配细节，确保“只改 iBOT++ 这一处”的消融实验忠实于原文且无歧义。
3. **筛选 2 个最有潜力、有顶会理论与实证支撑的 DINOv2 预训练机制改进方向**：围绕“为何 DinoBloom 分类强分割差、linear 输给 1-NN”以及“原始 DINOv2 机制（包括丢弃/改造 local crops、K 维原型交叉熵 + Sinkhorn/EMA centering、密集特征退化修复、特征几何/解耦）还有哪些已被顶会指出并成功修复的问题”，筛出最值得在 10 万血细胞图、过夜算力（4×RTX 3090）内验证的 2 个机制改进。
4. **DINOv2 领域续训（Continued Pretraining）的工程与公平基线口径**：确定从官方 DINOv2-S（224 输入）续训 10 万张图的步数、batch size、学习率、teacher EMA、DINO/iBOT head 初始化方式，以及如何避免在续训早期把 DINOv2 原有的优秀密集空间先验洗坏。

## 要回答的问题
- **Q1（TIPSv2 / iBOT++ 精确机制）**：TIPSv2（arXiv:2604.12012 或同系列论文）里的 `iBOT++` 到底改了什么？unmasked（可见）patch token 的目标分布、损失函数、梯度流向、与原 masked patch loss 的权重配比是什么？如果去掉视觉-语言分支，只放进纯视觉 DINOv2 续训，需要保留和省略哪些部分？（深度：要原文公式、算法细节和消融表）
- **Q2（改变 DINO / DINOv2 预训练机制的顶会工作——密集特征与空间表征）**：2022–2026 年顶会/顶刊（CVPR/ICCV/ECCV/ICLR/ICML/NeurIPS/TMLR）中，有哪些论文指出原始 DINO/DINOv2 预训练或续训存在**密集特征退化、patch 局部对齐不足、伪影 token、或分类与分割拉扯**的问题，并通过修改预训练/续训机制（例如 Gram anchoring、patch 邻域/空间对应一致性、改进 MIM/iBOT、register tokens、密集对比、前景/注意力引导裁剪等）在保持分类的同时显著提升分割/密集任务？（深度：要方法核心公式、计算开销、能否直接用于 DINOv2 续训）
- **Q3（改变 DINO / DINOv2 预训练机制的顶会工作——目标函数、原型分布与表征几何）**：有哪些顶会论文批评并改进了原始 DINO/DINOv2 的**核心目标函数**（如 K 维原型交叉熵、Sinkhorn-Knopp / EMA centering、温度锐化、KoLeo 正则、预测头），或者研究了**为什么自监督模型会出现 k-NN 与线性探针表现分裂 / 特征空间各向异性 / 域漂移下线性头崩盘**，并给出更优的训练损失或几何正则？（深度：要核心损失公式、优缺点和计算成本）
- **Q4（Local crops 的替代与改造）**：DinoBloom 和 RedDino 都删掉了 DINOv2 默认的随机 local crops（因为盲目小裁框容易切到纯背景或只切到半个细胞核）。文献中在通用视觉或医学/细粒度领域，有没有保留多尺度/局部表征收益同时避免“背景假正样本”的局部视图或局部对齐方案（如注意力/前景引导裁剪、空间坐标对齐的跨视角 patch 匹配、弱局部裁剪等）？（深度：要方法设计与消融结果）
- **Q5（“忽略医院染色偏色，但不变成色盲”的自监督颜色设计）**：在病理/细胞 SSL 或通用视觉 SSL（等变学习 Equivariant SSL、不对称视角增强 Asymmetric Augmentation、颜色感知/染色解耦 SSL）中，有哪些具体机制可以让模型对“跨医院/跨仪器的整体染色基底偏移”不变，却保留“细胞内部相对色彩与诊断属性”（如不对称视角 Teacher 看原图/弱扰动 vs Student 看物理染色迁移图、特征拆分/等变预测头、保留原色视图等）？（深度：要方法设计与消融表）
- **Q6（医学/病理领域基于 DINOv2 续训或改配方的实践）**：在组织病理、细胞学和血液学基础模型（除 DinoBloom、RedDino 外，如 UNI、Virchow、Phikon-v2、Hibou、RudolfV、Prov-GigaPath 等）中，大家对 DINOv2 做了哪些机制/配方改动？在 ~10 万图量级上从通用 DINOv2 续训时，通常训多少步、怎么初始化 DINO/iBOT head、怎么防止把原始密集特征训崩？（深度：要实验设置与消融）

## 我已经知道的（不用再找，请核实）
- 《DinoBloom: A Foundation Model for Generalizable Cell Embeddings in Hematology》MICCAI 2024：已读 R001 卡片和官方 `custom.yaml`。从 DINOv2 权重续训，关闭了 local crop loss（`local_crops_number: 1`），默认保留 ColorJitter(0.4,0.4,0.2,0.1, p=0.8)、RandomGrayscale(p=0.2)、Solarize(p=0.2)，用 Sinkhorn-Knopp centering，8×A100 跑约 4,000–8,000 步（读过 R001 卡片与代码）。
- 《RedDino: A foundation model for red blood cell analysis》MICCAI 2025：已读 R001 卡片。基于 DINOv2，去掉了 local crops，发现 KoLeo 在其 RBC 设置下有害，改用 224×224 非重叠 patch 预训练 2,000 步（读过 R001 卡片）。
- 《DINOv3》arXiv 2025：已读 R001 卡片。提出 Gram anchoring 稳定长训期间密集 patch 特征的退化（读过 R001 卡片，本次如需具体公式细节可补充核实）。
- 《TIPSv2: Advancing Vision-Language Pretraining with Enhanced Patch-Text Alignment》arXiv 2026（arXiv:2604.12012）：凭刚查到的检索摘要知道其提出了 `iBOT++`（让 unmasked visible tokens 也直接参与 iBOT loss）和 Head-only EMA，但**未读原文公式、超参数与纯视觉消融细节**，需重点核实原文。
- 《Stain Mix-Up》MICCAI 2021、《RandStainNA》MICCAI 2022、《SADA》arXiv 2024、《Benchmarking Self-Supervised Learning on Diverse Pathology Datasets》(Kang 等, CVPR 2023)：已在 R001 查清，无需重复写长卡片，除非涉及新的对比或 SSL 损失结合。
- 《Vision Transformers Need Registers》(Darcet 等, ICLR 2024) 与 《SINDER: Repairing the Singular Defects of DINOv2》(ECCV 2024 oral)：凭记忆/离线题录知道它们针对 DINOv2 的高范数伪影 token 与奇异缺陷，需核实是否适用于续训阶段。

## 方向（三路都要有）
- **本领域（血细胞 / 细胞学 / 组织病理 DINOv2 续训与染色 SSL）**：`DINOv2 continued pretraining pathology hematology`、`stain-invariant self-supervised learning DINO`、`pathology foundation model DINOv2 recipe UNI Virchow Phikon Hibou RudolfV`、`color equivariant stain decoupling self-supervised`。
- **相邻领域（通用计算机视觉改 DINO / DINOv2 预训练与密集特征增强）**：`improving DINOv2 pretraining dense representation`、`TIPSv2 iBOT++ unmasked tokens`、`DINOv2 dense post-training patch alignment`、`DINOv2 local crops replacement foreground guided`、`fixing DINOv2 collapse prototype loss alternative`、`DINOv2 Gram anchoring dense degradation`。
- **别的领域（表征几何、线性探针与 k-NN 分裂、等变自监督、防灾难性遗忘）**：`equivariant self-supervised learning color augmentation`、`asymmetric augmentation self-distillation teacher student`、`k-NN vs linear probe gap self-supervised anisotropy`、`feature collapse continued self-supervised pretraining`、`coding rate / cluster predict / patch correspondence SSL`。

## 不要的
- 纯临床应用、纯下游微调/LoRA 适配（不改预训练机制的）或纯综述类文章。
- 2021 年以前与 ViT / 自蒸馏 / MIM 无关的早期纯 CNN 对比学习综述（经典理论基石除外）。
- 目标检测专用 Grounding DINO / DETR-DINO（名称里带 DINO 但与自监督 DINO/DINOv2 无关的检测器论文！务必过滤掉）。
- 仅讨论大规模多模态文本对齐（CLIP 文本端工程）而无法迁移到纯视觉 DINOv2 续训的方法（TIPSv2 除外，但 TIPSv2 只关注其视觉侧 `iBOT++` 与 `Head-only EMA`）。
