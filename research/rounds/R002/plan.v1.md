---
round: R002
version: 1
author: gemini
---
# R002 · 实验方案：针对 DinoBloom 与 RedDino 短板的 DINOv2 血细胞续训机制对比（颜色重设计、iBOT++ 与两项顶会机制）

## 这一轮想弄清什么

R001 的事实结果（1 个固定划分，见 `R001/results.md`）暴露出当前血细胞基础模型的两难：DinoBloom-S 域内分类（70.96%）和 5-shot 分类（65.73%）很强，但跨库分类出现“线性头崩盘、1-NN 反超 +9.41 点”的分裂，且跨库 0-shot 分割仅 69.96%（落后于自然图像 DINOv2-S 的 74.67% 和 RedDino-S 的 79.40%），在强偏色下分割骤降 -21.98 点；而 RedDino-S 分割好，白细胞分类却大幅落后。

本轮在约 **10 万张**无泄露的 DinoBloom 同款血细胞数据上，从同一个通用 `DINOv2-S/14` 权重出发，用**相同数据流与相同 4,000 步过夜预算**，做 4 组干净的单机制对照续训（共 5 个模型：本地基线 `B0` + 4 个单点机制变体 `M1`–`M4`），直接回答四件事：
1. **颜色重设计（`M1` vs `B0`）**：只改颜色增强与视角对称性（借鉴 `hema-foundation` 的 Rank-2 经验光密度分解并结合顶会机制升级为“跨源物理重染 + 原色 Teacher 非对称对齐 + 去 Solarize”），能否让模型真正忽略医院偏色，同时**不变成色盲**（守住嗜酸/嗜碱与核-质相对染色诊断信息）？
2. **TIPSv2 `iBOT++` 单点消融（`M2` vs `B0`）**：只把 patch 自蒸馏从“仅 masked tokens”扩展为“masked + visible 全 patch”，放进纯视觉 DINOv2 续训到底能不能救回密集分割特征？
3. **两项顶会核心机制改进（`M3`、`M4` vs `B0`）**：分别独立验证 ① **跨染色密集 Gram Anchoring（DINOv3 启发）**能否锁住初始 DINOv2 的优良空间拓扑、根治续训导致的分割退化，以及 ② **SimDINOv2 编码率正则（ICML 2025 启发）**彻底拿掉 65,536 维原型交叉熵、Sinkhorn-Knopp 和 KoLeo 后，能否根治长尾血细胞的特征几何扭曲与“linear 远输 1-NN”的分裂？
4. **机制诊断与过夜稳跑**：先跑 200 步冒烟与防爆显存门控，再 4 卡满载过夜跑完 4,000 步主训与全套分类/分割/防色盲/表征几何评测，为下一轮（R003）融合成最终的血细胞基础大模型提供确凿的因果证据。

---

## 全轮统一预训练池与公平续训口径（E1–E4 共用）

- **10 万张无泄露预训练池（合计约 100,030 张）**：严格沿用 R001 确定的 13 源公开血细胞预训练草案与母图隔离清单，**严禁任何验证/测试折及已知跨划分重复样本进入**：
  - 原版 DinoBloom 11 个本地可用训练源：`BMC` HF `train` 分层抽 38,000（剔 R001 确认的跨划分异标重复与 1 张坏图；≤500 稀有类全留）、`AML-Hehr` 80% 训练患者抽 22,000（隔离跨患者重复 #13415/#18728）、`MLL23` 80% `train` 抽 14,000、`AML-Matek` 80% `train` 抽 10,000、`Raabin-WBC` 官方 `Train` 裁剪全留 **10,172**（剔 R001 目检确认与 TestA 近重复的 `pixels.tsv` #1148/#2141/#2127）、`NuClick-WBC` `train` 1,213、`Warty Pig` 285、`SSLSeg D1` 70% 210、`BCCD` `train` 205、`LISC` `Train` 180、`Aslan BCDD` 100；
  - 仓库补位 2 源（因本地无 Chula 706 张）：`Raabin Leukemia` 4 类分层抽 3,245、`KRD-WBC` 70% 420。
  - 若运行前已有统一去重清单，按实得去重数冻结为固定索引表 `train_pool_100k.parquet`，5 个模型共用同一份随机抽样顺序（draw trace）与几何裁剪流。
- **统一初始权重与训练预算**：全部 5 个模型均从本机已核验的通用 `DINOv2-S/14`（`models/dinov2/small/model.safetensors`，21M 参数，224×224 输入，16×16=256 patch tokens）起步，采用 `bf16` + PyTorch SDPA，**总计 4,000 更新步 × effective batch 256 = 1,024,000 次样本曝光（约 10.24 epochs）**；每 1,000 步存一次 EMA teacher 检查点（1k/2k/3k/4k）。
- **防爆显存与先小后大门控**：当前 GPU 0/1 被实验室他人占用约 4.9 GiB（各剩 ~19 GiB），GPU 2/3 空闲（各剩 ~24 GiB）。所有训练单卡峰值显存硬上限 **≤ 14 GiB**（优先 `microbatch=64 × 4 步累积`，`iBOT++` 分块算 patch logits 控显存）。阶段 1 先对 5 个模型各跑 **200 步冒烟测试**（校验无 NaN/Inf、峰值显存 ≤ 14 GiB、梯度与损失健康、开发集小探针不崩盘），全部绿灯才自动放行过夜 4,000 步主训。
- **开发集 vs 终测集严格隔离**：训练中 1k/2k/3k/4k 步的趋势曲线**只使用各库验证折（val）**；独立终测集（test）仅在训练完成后对选定检查点（默认最终 4,000 步，若某变体在 val 明确过拟合则另按 val 规则记录最优步）一次性评估。

---

## E1 · 本地 DinoBloom 默认基线（B0）与非对称物理染色续训对照（M1）

- **想弄清**：在完全相同的 10 万血细胞图与 4,000 步续训预算下，DinoBloom 默认配方（`B0`）是否会复现“分类强、分割退化、跨库 linear 远输 1-NN、强偏色下分割掉分大”的现象？**只改颜色机制**为“跨源 Rank-2 经验 OD 混合 + 非对称原色 Teacher + 去 Solarize”（`M1`），能否显著增强跨库与跨染色稳定性，同时保住细胞内诊断色彩（不变成色盲）？
- **数据**：预训练用上述 **10 万张无泄露预训练池**；阶段 0 颜色体检在预训练池抽取 2,000 张验证增强越界率，并用 `WBCAtt+` 官方 `val`（1,028 张，不进训练也不作终测）校验核-质明暗与色相翻转率（复用 R001 E3 口径）。
- **怎么做**：
  1. **阶段 0 · 预训练池 Rank-2 经验 OD 基底缓存与防毒图体检**：仅在 10 万张预训练池自身图像上（**严禁接触任何跨域测试库**），借鉴 `hema-foundation/src/hema_pretrain/od.py` 的物理分解方案，用 4 卡并行拟合每张图的 **Rank-2 经验非负光密度（OD）基底** $W\in\mathbb{R}^{3\times 2}$（仅采非白像素 OD 范数 $>0.15$，NNDSVDa 初始化 + 50 步乘法更新 + Gram 行列式护栏 $\det(W^\top W)>10^{-6}$），建立**按 13 个来源均衡抽样**的供体基底池（防止 38,000 张的 BMC 垄断风格）。重染时用精确 active-set 2 通道 NNLS 求解浓度 $H$ 并**保留残差项** $\text{res}=D-WH$，仅替换/插值基底 $W^*=\text{norm}((1-\alpha)W_s+\alpha W_d)$ 并温和缩放 $H$。抽查 24 张重染样图（仅存本机 `runs/`）并核查越界率与核-质顺序翻转率，确保彻底消除 R001 3-基底 SNMF 的“荧光洋红毒图”。
  2. **对照基线 `B0`（本地 DinoBloom 默认配方续训）**：从通用 `DINOv2-S/14` 骨干起步，新初始化 65,536 维 `dino_head` 与独立 `ibot_head` 并同步给 EMA teacher。沿用 DinoBloom 默认 `DataAugmentationDINO`：2 个 224×224 全局裁剪（面积 `[0.32, 1.0]`，翻转 + 90°旋转）、无 local crop 损失、ColorJitter `(0.4, 0.4, 0.2, 0.1, p=0.8)`、RandomGrayscale `(p=0.2)`、Solarize `(p=0.2)`、GaussianBlur；损失为 DINO + iBOT（Sinkhorn-Knopp centering，mask 采样概率 0.5、比例 `[0.1, 0.5]`）+ KoLeo (`0.1`)。**【改动】**DinoBloom 仓库 `custom.yaml` 实际调度总长为 100k 步（warmup 10k）且其 `local_crops_number: 1` 的 hack 写法会使全局 DINO 分母多除 2、且 GaussianBlur 包装器将概率反转为 `1-p`；为在 4,000 步有效收敛并保证与 `M1`–`M3` 严格可比，本轮将调度等比定为总 4,000 步（warmup 400 步，余弦退火，`base_lr=1.0e-4`，EMA `0.994→0.9995`），采用干净的 2-global 1:1 损失权重与正常高斯模糊概率。
  3. **颜色重设计 `M1`（AsymStain-OD，仅改颜色流，其余与 B0 逐位锁定一致）**：
     - **核心思想（忽略医院画笔 $W$，守住细胞相对染色结构 $H$ 与诊断色彩锚点）**：R001 E3 证明 Solarize 与大 Hue 抖动会严重破坏核-质色相顺序（翻转率 84.5%），而跨医院偏移本质上是染色基底 $W$ 和光源白平衡漂移；细胞内的嗜酸橘红颗粒 vs 嗜碱紫蓝颗粒、核-质相对深浅则由同图通道浓度比 $H_1/H_2$ 与残差决定。
     - **【改动】相对 `hema-foundation` 旧方案对称 80% 重染的升级（借鉴 CVPR 2022 Asymmetry）**：改为**非对称 Teacher-Student 染色视角**——**Teacher 端始终看原色图**（仅允许极轻亮度微调 $\pm 0.05$，**绝不做 OD 换色、Hue 旋转、灰度化或 Solarize**），作为真实的血细胞相对色彩锚点；**Student 端**以 80% 概率施加跨源 Rank-2 OD 基底插值（$\alpha\sim U(0.2,1.0)$，浓度缩放限 $\exp(U(-0.15,0.15))$，保留残差），叠加轻量光源抖动（亮度/对比度 $\pm 0.2$、饱和度 $\pm 0.1$、**Hue 锁死 $\le 0.02$**、**彻底删除 Solarize**），并保留 10% 概率灰度化（借鉴 Kang et al. CVPR 2023，小比例灰度化逼迫 Student 学会脱离绝对色相的染色质结构，但因 Teacher 看原色，Student 仍必须对齐原色表征而不会变色盲）。
- **参照**：基线配方学自 [DinoBloom](https://arxiv.org/abs/2404.05022)（MICCAI 2024）与官方代码；OD 分解与残差保留借鉴 [Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11)（MICCAI 2021）与本机 `/public/home/jjhe/home/hema-foundation/src/hema_pretrain/od.py`；非对称弱 Teacher / 强 Student 视图依据 [On the Importance of Asymmetry for Siamese Representation Learning](https://openaccess.thecvf.com/content/CVPR2022/html/Wang_On_the_Importance_of_Asymmetry_for_Siamese_Representation_Learning_CVPR_2022_paper.html)（CVPR 2022）；保留小概率灰度化依据 [Kang 等](https://arxiv.org/abs/2212.04690)（CVPR 2023 表 7）。
- **谁和谁比**：`B0`（本地 DinoBloom 默认配方）vs `M1`（AsymStain-OD），同初始 `DINOv2-S` 权重、同 10 万数据与抽样顺序、同几何裁剪、同 4,000 步预算；同时外挂对照 R001 已测的通用 `DINOv2-S` 与官方 `DinoBloom-S`（注：数据与步数不同，仅作外部水位标尺）。
- **正常应该看到**：阶段 0 Rank-2 OD 拟合成功率 $>98\%$、无荧光毒图、Lab 越界率压到 $<10\%$（对比 R001 默认抖动 35.15% 与含 AML 3-基底混合 62.67%）、核-质色相翻转率 $<5\%$（对比 Solarize 84.5%）；`B0` 分类相对初始 `DINOv2-S` 提升 5–15 点，但跨库 0-shot 分割相对 `DINOv2-S`（74.67%）停滞或下降 2–6 点；`M1` 在同图染色偏移和跨库/跨设备迁移上掉分比 `B0` 少 2–8 点（分割强偏色漂移显著收敛），且嗜酸色相敏感度与 `WBCAtt+` 胞质/颗粒颜色属性探针与 `B0` 相当或更高（未变色盲），域内分类波动在 $\pm 1.5$ 点内。
- **看到什么算意外**：三种信号均值得深挖——① **意外 A（强正面）**：仅改颜色就大幅压低来源指纹（从 ~98% 降到 85% 以下）并修复跨库 linear 远输 1-NN，说明跨域崩盘主要源于不真实颜色增强；② **意外 B（反常识）**：`M1` 在真实跨库或同图强抖动上反而输给 `B0`，说明激进的 ColorJitter+Solarize 虽然不真实却提供了更宽的分布外正则，或原色 Teacher 限制了跨色不变性；③ **意外 C（色盲警报）**：`M1` 灰度与原图差近乎为 0，但 `WBCAtt+` 颗粒颜色属性或嗜酸/嗜碱细类召回低于 `B0` 超过 3 点，说明 OD 混合过强需收窄 $\alpha$。
- **要看的细节**：保存阶段 0 的 24 张原图 vs Rank-2 OD 跨源重染对比拼图（仅本机）、OD 拟合失败样本清单与按来源统计的供体应用次数；记录 `B0`/`M1` 全程训练损失、梯度范数、每 1k 步的 val 分类/分割曲线；下游评估统一由 E4 完成。
- **代价**：阶段 0 数据整理与 OD 缓存约 0.5 小时（4 卡 + 96 核 CPU）；200 步冒烟约 0.15 小时；`B0` 与 `M1` 各约 2.0–2.5 GPU·小时（分占 2 卡并行，墙钟约 2.5 小时），1 个种子。
- **局限**：Rank-2 经验 OD 分解未经化学光谱标定，且跨源基底仅来自 13 个预训练源（不含留出测试域），对完全超出预训练池色域的极端仪器偏色覆盖有限；单次预训练种子。

---

## E2 · TIPSv2 风格 iBOT++ 全 patch 自蒸馏单点消融（M2）

- **想弄清**：研究员专门关注的 TIPSv2 `iBOT++`（把 patch 自蒸馏监督从仅 masked tokens 扩展到全部 visible + masked tokens），在**去掉图文对比分支、只改这一处**放进纯视觉血细胞 DINOv2-S 续训后，能否有效锚定可见 patch 的局部语义，从而在不损伤（甚至提升）分类的前提下显著提高分割（dense 特征）质量？
- **数据**：与 E1 完全相同的 **10 万张无泄露预训练池**、完全相同的抽样顺序（draw trace）与几何/颜色增强流。
- **怎么做**：
  1. **严格单变量改动**：除 patch 级自蒸馏损失从 `iBOT` 换为 `iBOT++` 之外，骨干初始化（通用 `DINOv2-S`）、65,536 维独立 `dino_head`/`ibot_head`、增强配方（与 `B0` 完全相同）、学习率调度、EMA、KoLeo 与 4,000 步预算全部与 `B0` **100% 锁定一致**。
  2. **【改动】受 TIPSv2 `iBOT++` 启发的纯视觉明确定义（补齐原文在纯视觉 DINOv2 上的 3 项实现歧义）**：
     - 沿用 `B0` 的 `mask_sample_probability = 0.5` 与块掩码比例 `[0.1, 0.5]`；在被选入 patch 损失的视图上，student 仍接收 masked 图像 $I_{\text{mask}}$，teacher 接收对应的完整图像 $I$（stop-gradient）。
     - 将原始 iBOT 的 $\mathcal{L}_{\text{iBOT}} = -\frac{1}{\sum m_i}\sum_{i=1}^N m_i\, q_i^\top \log p_i$ 替换为 **TIPSv2 §3.3 式(3)** 的全 patch 等权均值：
       $$\mathcal{L}_{\text{iBOT++}} = -\frac{1}{N}\sum_{i=1}^{N} q_i^\top \log p_i$$
       即 **masked 与 visible 全部 $N=256$ 个 patch 等权参与交叉熵**，且同步将全部 256 个 patch 的 teacher logits 送入 Sinkhorn-Knopp 目标归一化（保持与 `B0` 相同的 centering 机制，**不引入** TIPSv2 中依赖 CLIP 文本约束才能稳定的 Head-only EMA，也不改 masking 比例）。
     - **显存防爆实现**：针对 256 个 patch 乘 65,536 原型头易爆显存的风险，将全 patch 的 `ibot_head` 前向与交叉熵按每块 1,024–2,048 个 token **分块计算（chunked projection & loss）**，在阶段 1 的 200 步冒烟中强制验收峰值显存 ≤ 14 GiB。
- **参照**：[TIPSv2: Advancing Vision-Language Pretraining with Enhanced Patch-Text Alignment](https://arxiv.org/abs/2604.12012)（CVPR 2026，§3.2–3.3 式(2)–(3)、图 2、表 3–4）；基础训练框架参照 [DinoBloom](https://arxiv.org/abs/2404.05022) / DINOv2。注：TIPSv2 原文表 4 是在图文对比预训练（ViT-g, WebLI）下测得，ADE150 零样本分割 3.5→17.6、ImageNet k-NN 83.2→84.4，但 VOC 线性分割 82.8→82.5（作者报告，仅供参考，未本地验证），纯视觉小数据续训属**本轮首次实证检验**。
- **谁和谁比**：`M2`（`B0` + `iBOT++`）直接对比 `B0`（标准 `iBOT`），其余变量全部固定。
- **正常应该看到**：训练日志中 visible patch 对 teacher 的交叉熵损失平滑下降（呼应 TIPSv2 图 2，而 `B0` 的 visible patch 损失维持高位或漂移）；下游非参数/少样本余弦原型分割与跨库 0-shot 分割比 `B0` 提升 +1.5 至 +4.5 mIoU，分类（k-NN 与 linear）与 `B0` 持平或小幅提升 +0.5 至 +2.0 点。
- **看到什么算意外**：① **意外 A（纯视觉失效或共振坍缩）**：去掉 CLIP 文本后，对 100% patch 强行自蒸馏反而加速早期随机 `ibot_head` 的共振坍缩，导致分割或分类低于 `B0` 超过 2 点，证明 `iBOT++` 的收益高度依赖文本锚定；② **意外 B（低成本大反超）**：仅改这一处就让 `M2` 跨库 0-shot 分割追平或反超初始 `DINOv2-S`（74.67%）且分类不降，成为极易组合的黄金组件。
- **要看的细节**：在训练日志中**分别拆开记录 masked patch 损失与 visible patch 损失曲线**（对比 `B0` 只算监控不反传的 visible patch 损失），直观核验 visible tokens 到底有没有被锚住；保存 1k/2k/3k/4k 检查点交 E4 统一评估。
- **代价**：200 步冒烟约 0.1 小时；4,000 步主训约 2.3–2.8 GPU·小时（略慢于 `B0` 因 patch head 计算量增约 2–3 倍，单卡独立运行，墙钟约 2.5 小时），1 个种子。
- **局限**：属于受 TIPSv2 启发的纯视觉迁移（沿用 DINOv2 的 Sinkhorn-Knopp、mask 采样概率 0.5 与全模型 EMA，不含文本分支与 Head-only EMA），不能等同于 TIPSv2 原文完整多模态配方的复现；单种子。

---

## E3 · 两项顶会机制改进的独立验证：跨染色密集 Gram Anchoring（M3）与 SimDINOv2 编码率正则（M4）

- **想弄清**：针对 DinoBloom/RedDino 最深层的两个结构性难题——① **续训中 patch 局部一致性退化、分类强而分割弱**，以及 ② **65,536 维原型交叉熵 + Sinkhorn-Knopp + KoLeo 在 10 万长尾血细胞上导致冷启动冲击与跨库 linear 远输 1-NN**——分别独立测试两项来自 2025 顶会/大组的机制改进（`M3` 护空间几何、`M4` 重构目标与表示几何），看各自能带来多大独立突破、分别补齐哪块短板。
- **数据**：与 E1/E2 完全相同的 **10 万张无泄露预训练池**、相同抽样顺序与 4,000 步预算。
- **怎么做**：在严格对齐 `B0` 的基础上，分别独立跑 2 个单机制变体（先不做融合，保持干净因果归因）：
  1. **Idea 1 · `M3`（跨染色密集 Gram Anchoring，借鉴 DINOv3 §4.2）**：
     - **核心动机**：DINOv3 §4.1 发现长训中 patch token 会不断向 CLS 塌缩、导致分类涨而分割掉；R001 事实更显示初始通用 `DINOv2-S` 的跨库 0-shot 分割（74.67%）与抗偏色稳定性（漂移 0.049）本来就远强于续训后的 `DinoBloom-S`（69.96%，漂移 0.208）。与其靠盲目小裁框（local crops 易切到纯背景）赌密集特征，不如直接锚定每个视野内部 $P\times P$ patch 间的**相对几何相似度矩阵**！
     - **具体做法**：保留 `B0` 的全部设置，仅新增一个**冻结的初始通用 `DINOv2-S` 作为 Gram Teacher**（不消耗反向显存）。对每个全局视图，Gram Teacher 接收**相同几何裁框但未施加破坏性颜色增强的原色图像**，输出 L2 归一化 patch 特征 $X_g\in\mathbb{R}^{256\times 384}$；Student 接收带增强的未掩码全局视图，输出 L2 归一化 patch 特征 $X_s\in\mathbb{R}^{256\times 384}$。在总损失中加入 **DINOv3 式(2)** 的归一化 Gram 锚定项：
       $$\mathcal{L}_{\text{Gram}} = \frac{1}{P^2}\left\| X_s X_s^\top - X_g X_g^\top \right\|_F^2$$
       因为只约束 patch 间的相对拓扑关系（核内互相似、核-质互斥、细胞-背景分离），不锁死特征绝对坐标，所以血细胞新分类语义仍可自由生长，同时兼得“防空间遗忘 + 跨颜色结构不变”。
     - **【改动】**相对 DINOv3 原文在 1M 步后启用并每 10k 步刷新 Gram Teacher，本轮是 4,000 步小数据续训，故从第 0 步即启用冻结初始 `DINOv2-S` 作 Gram Teacher（并喂入原色对应裁框实现跨色结构锚定）；权重 $w_{\text{Gram}}$ 默认取 `2.0`（对应 DINOv3 附录 B 量级），在阶段 1 的 200 步冒烟中核验 $w_{\text{Gram}}\mathcal{L}_{\text{Gram}}$ 与 $\mathcal{L}_{\text{iBOT}}$ 的梯度范数比（若偏离 `0.3–1.0` 倍范围超过 5 倍，按训练统计一次性标定常数因子并记入配置，严禁碰测试集）。
  2. **Idea 2 · `M4`（SimDINOv2 高斯编码率正则，借鉴 ICML 2025 SimDINOv2 §2.3 & Algorithm 2）**：
     - **核心动机**：正面回应“DINO 的 $K=65,536$ 维原型交叉熵是否适合血细胞”这一核心问题。标准 DINOv2 续训必须随机冷启动两个 65,536 维大原型头（仅最后一层权重就高达 33.6M 参数，大于整个 21M 骨干），且 Sinkhorn-Knopp 强行等分簇 + KoLeo 最近邻对数排斥（Virchow2 §3.2 亦指出 KoLeo 在高重复细胞图上产生梯度尖峰）容易把长尾血细胞切碎成各向异性微簇，可能是跨库 linear 崩盘而 1-NN 强的重要诱因。
     - **具体做法**：严格按 SimDINOv2 §3.1 与 Algorithm 2，保留 3 层轻量化 MLP 投影头（2048→256 维 + L2 归一化），**彻底移除 65,536 维 weight-normalized 原型线性层、softmax、Sinkhorn-Knopp centering、温度调度与 KoLeo**。Student 与 EMA Teacher 直接在归一化 256 维空间用平方 $\ell_2$ 距离对齐 CLS 与 masked patches，并用显式**高斯编码率（Coding Rate）最大化**维持满秩各向同性表示：
       $$\mathcal{L}_{\text{SimDINOv2}} = \frac{1}{2}\left(\mathbb{E}\left[\tfrac{1}{2}\|z_s^{\text{CLS}} - z_t^{\text{CLS}}\|_2^2\right] + \mathbb{E}\left[\tfrac{1}{2}\|z_s^{\text{patch},m} - z_t^{\text{patch},m}\|_2^2\right]\right) - \gamma\, R_\epsilon\!\left(\operatorname{Cov}(z_s^{\text{CLS}})\right)$$
       其中 $R_\epsilon(\Gamma) = \frac{1}{2}\log\det\!\left(I + \frac{d}{\epsilon^2}\Gamma\right)$ 在 `float32` 下计算（使用当前有效 batch 的 CLS 协方差，默认 $\epsilon=0.05$，$\gamma$ 依据论文 Theorem C.1 的梯度平衡尺度 $\Theta(\epsilon\sqrt{n}/(d\sqrt{\min(d,n)}))$ 设定并在 200 步冒烟中校验对齐项与编码率项梯度量级及特征有效秩）。
     - **【改动】**SimDINOv2 原文在 ImageNet-1K 上从头预训练 100 epochs 且含 10 个 local crops；本轮首次将其迁移至官方 `DINOv2-S` 权重上的 10 万血细胞领域续训（2 global crops，与 `B0` 严格同数据同增强同 4,000 步预算），并在 `B0` 相同的 `warmup 400 步` 期间用稍高头学习率倍率（如投影头 $5\times$、骨干 $1\times$，借鉴 NeCo 续训保护经验）防止早期随机 256 维 MLP 冲击骨干。
- **参照**：`M3` 参照 [DINOv3](https://arxiv.org/abs/2508.10104)（arXiv 2025，§4.1–4.3 式(2)–(3)、图 5–10、附录 B）；`M4` 参照 [Simplifying DINO via Coding Rate Regularization（SimDINOv2）](https://arxiv.org/abs/2502.10385)（ICML 2025，§2.2–2.3、§3.1、表 1、表 3、Algorithm 2；原文 ViT-B 100 轮报告 ImageNet linear 77.2→79.7、ADE20K 冻结分割 32.5→36.9，作者报告仅供参考，未本地验证），并结合 [Virchow2](https://arxiv.org/abs/2408.00738)（§3.2 对 KoLeo 在高重复细胞图上的分析）与 [NeCo](https://arxiv.org/abs/2408.11054)（ICLR 2025，续训时差异化骨干/头学习率思路）。
- **谁和谁比**：`M3`（`B0` + Gram Anchoring）与 `M4`（SimDINOv2 目标替换），各自与 `B0` 在完全相同的 10 万数据、相同增强、相同 4,000 步预算下逐一单挑；同时横向与 `M2`（`iBOT++`）比谁更会护 dense 特征、与 `M1` 比谁更稳健。
- **正常应该看到**：`M3`（Gram Anchoring）的 patch-to-CLS 余弦相似度显著低于 `B0`，跨库 0-shot 分割比 `B0` 提升 +3 至 +7 mIoU（守住或超过初始 `DINOv2-S` 的 74.67%），强偏色分割特征漂移显著收敛，同时域内与 5-shot 分类与 `B0` 差值在 $\pm 1.5$ 点内；`M4`（SimDINOv2）训练速度比 `B0` 快 15–25%、CLS 有效秩更高、跨库“linear 落后 1-NN”的倒挂缺口比 `B0` 收窄 3–8 点或转正，线性分类与冻结分割均有望提升 +1.5 至 +4.0 点。
- **看到什么算意外**：① **意外 A（`M3` 锁死细类语义或逼近 RedDino）**：若 `M3` 分类低于 `B0` 超过 3 点，说明固定通用 `DINOv2-S` 的 Gram 矩阵对细胞内部纹理约束过死（下轮改中期刷新 Gram Teacher）；反之若跨库 0-shot 分割冲破 78% 逼近 `RedDino-S`（79.40%）且分类保持 DinoBloom 水准，则是直冲顶会的核心突破；② **意外 B（`M4` 续训不收敛或双赢翻盘）**：若 `M4` 出现有效秩骤降或 4,000 步欠收敛（低于 `B0` 超过 3 点），说明编码率目标需要更长训练或更多局部视图；反之若无 65,536 原型头、无 Sinkhorn、无 KoLeo 仍同时赢过 `B0` 的线性分类和分割，则直接推翻血细胞 SSL 必须用大原型交叉熵的默认假设。
- **要看的细节**：`M3` 单独记录 `L_Gram` 曲线与核-质-背景 patch 相似度矩阵热图（对比 `B0` 与初始 `DINOv2-S`）；`M4` 实时记录对齐损失、编码率 $R_\epsilon$、CLS 协方差条件数与有效秩曲线；两者的 1k/2k/3k/4k 检查点均交 E4 统一评测。
- **代价**：200 步冒烟各约 0.1 小时；`M3` 4,000 步约 2.3–2.8 GPU·小时（多一次冻结 `DINOv2-S` 224 无梯度前向，增加耗时约 15–20%）；`M4` 4,000 步约 1.6–2.0 GPU·小时（去掉 65,536 原型头与 Sinkhorn 反而更快），1 个种子。
- **局限**：`M3` 仅采用固定初始 224 Gram Teacher（未启用 DINOv3 §4.3 耗时翻倍的 448 高分辨 Gram Teacher，若有效则在 R003 升级验证）；`M4` 的 $\gamma$ 依赖冒烟阶段的一次性梯度量级校准，尚未做大范围网格搜索；单种子。

---

## E4 · 全模型统一基准大考、防色盲体检与特征几何机制解剖

- **想弄清**：本轮训出的 5 个同预算模型（`B0`、`M1-AsymStain`、`M2-iBOT++`、`M3-Gram`、`M4-SimDINOv2`），在“域内/跨域分类、linear vs 1-NN 分裂、域内/跨域分割（0-shot / 5-shot / 全量）、抗染色偏移与防色盲、特征几何健康度”五个维度上到底各自赢在哪、输在哪？能否用实测几何指标彻底解释“为什么 DinoBloom 配方会 linear 输 1-NN 且分割弱”？
- **数据**：100% 复用 R001 固定无泄露划分与已验证母图缓存（**零新数据整理、零重跑 R001 旧基线**，直接横向对齐 R001 的 `DINOv2-S`、`DinoBloom-S`、`RedDino-S`、`DINOv3-S`）：
  - **选步监控开发集（仅用 `val` 折）**：分类 `val`（BMC val、Acevedo/WBCAtt+ val、KU-13 val）+ 分割 `val`（WBCAtt+ val、SSLSeg D1/D2 验证子集），用于画 0 / 1k / 2k / 3k / 4k 步的动态双曲线。
  - **分类终测池**：域内 4 库（`BMC test`、`AML-Matek` 留出、`Raabin TestA`、`MLL23` 留出）+ 跨域 7 项（`Acevedo PBC`、`KU-Optofil test`、`HRLS`、`MDS-BM`、`WBCBench 2026` 干净图、`CytologIA` 框裁、`Raabin TestB` 跨显微镜 + `LeukemiaAttri` 100X 四设备 4×4 迁移与 100X→40X 跨倍率）。
  - **分割终测池**：组 A 四库三类分割（`SSLSeg D1`、`Raabin` 739/188、`SSLSeg D2` 70/30、`WBCAtt+` 3,099，跑 4×4 跨库 0-shot + 域内全量 + 5-shot BN 线性头与无训练余弦原型）+ 组 B/C 补充（`NuClick-WBC val`、`BM-Cells49 fold1test`）。
  - **颜色鲁棒性 + 防色盲专项**：复用 R001 E2 固定同图扰动测试子集（`Acevedo/5`、`KU/13`、`WBCAtt+` 分割，精选关键条件：原图、重构、远端 OD 模板 1.0、全通道 1.8、ColorJitter 2.0、灰度、Solarize）+ R001 E3 嗜酸色相旋转 +90° + **`WBCAtt+` 专家形态/颜色属性探针**（颜色轴 `cytoplasm_colour`、`granule_colour` vs 形态轴 `nucleus_shape`、`chromatin_density`、`granularity`，官方 train 训线性头、test 测 macro-F1）+ 六库来源指纹识别。
- **怎么做**：
  1. **动态演化曲线（选步无泄露）**：对 5 个模型的 0/1k/2k/3k/4k 检查点，仅在 `val` 折跑快速冻结分类探针（linear & 1-NN）与冻结分割原型/线性探针，绘制“分类 vs 分割随步数变化曲线”，直观定位 `B0` 分割开始掉分的拐点，并按统一规则（默认 4,000 步；若某模型 val 综合分在早步高出末步 $>3$ 点则同步注明 val-best 步）锁定终测检查点。
  2. **下游全套终测（与 R001 完全同口径）**：复用 `exp/R001/` 的分类（`classify.py`）、分割（`dense.py`，448 输入，32×32 patch）、跨库 6 域迁移矩阵（`matrix.py`，同时报 Linear 与余弦 1-NN）、设备专项与同图颜色偏移管线，只对 5 个新模型跑特征提取与探针，与 R001 已落盘的 `DINOv2-S`、`DinoBloom-S`、`RedDino-S`、`DINOv3-S` 合并出总对比表与雷达图。
  3. **防色盲双维评测**：把“抗医院整体偏色能力（同图 OD 模板切换/跨库掉分越小越好、六库来源指纹越低越好）”设为横轴，把“细胞诊断色彩保留度（`WBCAtt+` 胞质色/颗粒色属性 macro-F1、嗜酸/嗜碱细类召回、原图相对灰度的正向增益）”设为纵轴，绘制 9 个模型的“抗偏色 vs 留色”帕累托前沿图。
  4. **表征几何显微镜（解谜 R001 现象）**：在统一的 6 库平衡样本（1,890 张）与 `WBCAtt+` 测试图上，计算每个模型的 ① **CLS 特征奇异值谱与有效秩（Effective Rank）**（核查各向同性与 linear vs 1-NN 差距的相关性）、② **Patch-to-CLS 平均余弦相似度**（直接验证 DINOv3 §4.1 的 patch 塌缩假说）、③ **核内 / 核-质 / 核-背景 patch 余弦分离度**、④ **patch L2 范数极值比**（核查是否出现高范数伪影 token）。
- **参照**：下游分类/分割/跨库/同图偏移口径完全沿用 R001（分别学自 [DINOv3](https://arxiv.org/abs/2508.10104) 附录 D.1/D.7、[Can You Trust Frozen Hematology Foundation Models under Acquisition Shift?](https://arxiv.org/abs/2608.25148) 与 [Prototypical Networks](https://arxiv.org/abs/1703.05175)）；表征有效秩与奇异值谱参照 `guides/surprise.md` 及 [Understanding Contrastive Representation Learning through Alignment and Uniformity](https://arxiv.org/abs/2005.10242)；patch-to-CLS 退化诊断参照 [DINOv3](https://arxiv.org/abs/2508.10104) §4.1。
- **谁和谁比**：5 个同预算新模型（`B0`、`M1-AsymStain`、`M2-iBOT++`、`M3-Gram`、`M4-SimDINOv2`）两两横向对比，并外挂 R001 的 `DINOv2-S`（0 步起点）、`DinoBloom-S`、`RedDino-S`、`DINOv3-S` 作标尺。
- **正常应该看到**：在 0→4k 步 `val` 曲线上，`B0` 呈“分类上升、分割平缓或下滑、patch-to-CLS 相似度攀升”，而 `M3-Gram`（和/或 `M2-iBOT++`）显著压低 patch-to-CLS 相似度并拉升分割；帕累托图上 `M1-AsymStain` 相对 `B0` 向“更低偏色掉分 + 更高 `WBCAtt+` 颜色属性保留”右上方移动；特征几何上 `M4-SimDINOv2` 有效秩最高且跨库 `linear - 1-NN` 明显优于 `B0`，至少 1–2 个机制实现“分类不输 `B0`、分割反超 `B0` 并逼近/超越 `DINOv2-S`（74.67%）”。
- **看到什么算意外**：① **意外 A（全员仍现 linear 输 1-NN）**：连高有效秩的 `M4-SimDINOv2` 也同样出现跨库 linear 远输 1-NN，说明分裂真凶不是原型头而是多源域均值平移（协变量偏移），将直接导向测试时域中心化/对齐思路；② **意外 B（非颜色机制顺手治好强偏色崩塌）**：`M3-Gram` 或 `M4-SimDINOv2` 未改颜色增强却大幅压低了强偏色分割掉分，说明 R001 看到的强偏色崩塌（-21.98 点）根源在于 patch 塌缩造成的决策边界脆弱；③ **意外 C（全员不胜 `B0`）**：4 个机制综合均不优于 `B0`，需排查 4,000 步预算或冷启动学习率是否主导了差异。
- **要看的细节**：
  - 逐模型保存完整逐样本预测 `csv.gz`、按来源/类别/面积分组表、每模型 16 张最高损失分类错例与 16 张最低 Dice 跨库分割拼图（特别抽检 R001 中 `DinoBloom-S` 发生前景-背景反转的强偏色样本，看 `M1`–`M4` 是否修复！）；
  - 必画 5 张核心诊断图（放 `research/rounds/R002/charts/`）：① 0–4k 步 `val` 分类 vs 分割双演化曲线；② 9 模型总性能雷达图（复用 R001 E4 六轴）；③ 跨库 30 方向 `Linear vs 1-NN` 哑铃对比图；④ “抗染色偏移 vs 诊断色彩保留（WBCAtt+ 颜色属性）”帕累托散点图；⑤ 表征几何诊断图（CLS 奇异值谱/有效秩 + Patch-to-CLS 相似度 + 核/质/背景 patch 自相似热图）。
- **代价**：约 7–9 GPU·小时（3–4 卡与预训练第 2 批交错并行 + 96 核 CPU 并行拟合全部 sklearn 分类头、来源探针、属性探针与几何诊断，纯追加收尾墙钟约 1.5–2.0 小时），复用 R001 全部旧基线结果，零重复计算。
- **局限**：`WBCAtt+` 颜色属性探针仅覆盖 5 类成熟外周血白细胞（不含骨髓幼红/原始细胞嗜碱性评估）；由于 5 个新模型均在 10 万图、4,000 步下训练，与官方 `DinoBloom-S`（~30 万图、8×A100）和 `RedDino-S`（125 万红细胞 patch）的对比仅作外部水位参考，严格因果结论仅在 `B0` 与 `M1`–`M4` 之间成立。

---

## 本轮合计与过夜算力编排

- **总计算量估算**：约 **19–24 GPU·小时**（数据准备与 OD 缓存 ~1.5 GPU·h + 5 模型冒烟 ~0.5 GPU·h + 5 模型 4,000 步主训 ~10–12.5 GPU·h + E4 统一评测 ~7–9 GPU·h）。
- **并行后墙钟时间（过夜实等时间）**：约 **5.5–6.5 小时**（今晚启动，明早醒来即可全部跑完并自动汇总好图表与诊断材料）。
- **四卡防爆与先小后大执行编排（适配实验室共用卡实情）**：
  - **显存红线**：开工前先跑 `./bin/lab resources` 复核四卡余量（当前 GPU 0/1 剩 ~19 GiB，GPU 2/3 剩 ~24 GiB）。所有训练任务默认设 `microbatch=64 × 4`（effective batch 256，bf16 + SDPA），其中显存稍高的 `M2-iBOT++`（分块 logits）和 `M3-Gram`（多一个冻结 21M 教师前向）优先派发到空闲满显存的 **GPU 2、GPU 3**，显存最轻的 `B0`、`M1`（以及后续 `M4`）派发到 **GPU 0、GPU 1**，确保单卡峰值显存 **≤ 14 GiB**，不与实验室他人任务撞车 OOM。
  - **流水线 4 阶段（严格先小实验、再无人值守过夜大实验）**：
    1. **阶段 0（约 0.5h，4 卡 + 32 核 CPU）**：构建统一无泄露 `train_pool_100k.parquet` 与固定抽样序列；4 卡并行拟合 10 万张图的 Rank-2 OD 基底缓存并输出 24 张重染样图和越界体检表（全部缓存共享，只算一次）。
    2. **阶段 1（约 0.25h，4 卡并行冒烟门控）**：5 个模型依次/并行跑完 **200 步冒烟验收**（约 4–5 分钟/模型），自动检查：① 零 NaN/Inf；② 峰值显存 ≤ 14 GiB；③ 吞吐达标（预估 4k 步 ≤ 3h）；④ `M3` 的 Gram 梯度比与 `M4` 的 coding-rate 梯度比及有效秩正常；⑤ 200 步 val 探针未崩盘。冒烟全通过才进入阶段 2；若单个变体冒烟异常，只停下该项并记录日志，其余已绿灯项照常过夜跑。
    3. **阶段 2（约 2.5h，4 卡全速第 1 批主训）**：GPU 0 跑 `B0`、GPU 1 跑 `M1-AsymStain`、GPU 2 跑 `M2-iBOT++`、GPU 3 跑 `M3-Gram`（各 4,000 步）；期间空闲 CPU 核预备评估数据集索引与复用 R001 缓存链接。
    4. **阶段 3（约 2.5–3.0h，训练与评测无缝错峰交错）**：第 1 批最先空出的卡（预计 GPU 0 或 1）**立刻接续启动 `M4-SimDINOv2`（4,000 步，无 65,536 原型头约 1.6–2.0h 完工）**；其余 3 张空闲卡**立刻开始并行跑已完工 4 个模型的 E4 特征提取与分割头训练**（每卡领 1 个模型，不排队空转），96 核 CPU 并行跑 20–32 进程的 sklearn 分类探针、来源/属性探针与表征几何统计。`M4` 完工后立刻补评 `M4`，最后统一生成 5 张诊断图与完整逐样本核对表。
- **建议优先批准顺序**：若研究员想先小步验证，可优先批 `E1 + E4`（先跑基线与颜色重设计）；若准备今晚一次性过夜出全套横向对照，建议 **E1、E2、E3、E4 全部批准**（彼此训练完全独立，4 卡正好满载利用一晚上）。

---

## 我亲自读过

| 论文 | 亲自读了哪几节 | 对本轮设计的直接影响 |
|---|---|---|
| [TIPSv2](https://arxiv.org/abs/2604.12012)（CVPR 2026） | §3.1–3.5（式(2)–(3)、图 2、表 2–3） | 确认 `iBOT++` 的本质是对 masked + visible 全部 patch 等权施以同位置 teacher 原型交叉熵（而非另造目标或取消 masking），且确认 `Head-only EMA` 强依赖 `L_CLIP` 防止编码器坍缩，因此本轮纯视觉迁移明确保留全模型 EMA、仅改 `iBOT++` 损失，并分块计算防 65536 logits 爆显存。 |
| [DINOv3](https://arxiv.org/abs/2508.10104)（arXiv 2025） | §4.1–4.3（式(2)–(3)、图 5–10） | 看到作者实证“全局分类单调上升但 patch 与 CLS 相似度升高导致分割退化”，确认 `Gram Anchoring` 是对 L2 归一化 patch 的 $P\times P$ 相似度矩阵做 Frobenius 锚定（允许特征绝对方向自由移动），据此设计出本轮 `M3`：用初始冻结 `DINOv2-S` 对原色裁框作跨染色 Gram Teacher，直接堵住续训洗坏空间先验的缺口。 |
| [SimDINO / SimDINOv2](https://arxiv.org/abs/2502.10385)（ICML 2025） | §2.2–2.3、§3.1、附录 D（Algorithm 1–2）、附录 E（表 4） | 亲自核实 SimDINOv2 **保留** 3 层 MLP (2048→256) + L2 归一化、仅移除 65,536 维原型层/softmax/Sinkhorn/KoLeo（避免凭记忆误写“无投影头”），并据此采用 Algorithm 2 的 CLS+masked patch $\ell_2$ 对齐与 float32 高斯编码率 $R_\epsilon$，按 Theorem C.1 尺度并在 200 步冒烟中校验 $\gamma$。 |
| [Near, far / NeCo](https://arxiv.org/abs/2408.11054)（ICLR 2025） | §3（式(1)–(7)、ROI-Align 与可微排序）、§4.1 | 确认 NeCo 只有密集排序损失（无 CLS 分类保障）且可微排序随参考 patch 数平方级占显存，因此本轮不将其作为单卡主方法，而是吸收其“续训保护预训练骨干（头学习率高于骨干）”的工程经验到 `M4` 中，并优先选择与分类天然兼容的 DINOv3 Gram Anchoring。 |
| [Virchow2](https://arxiv.org/abs/2408.00738)（arXiv 2024） | §3.1–3.2（图 2、增强与组织冗余分析） | 确认在高度重复的显微/细胞图像中，Solarization 会制造无益色彩分布、而 KoLeo 的最近邻对数排斥在相似样本极近时会产生剧烈梯度尖峰——直接支撑 `M1` 彻底删除 Solarize，以及 `M4` 用平滑的编码率体积最大化替代 KoLeo。 |
| 本机旧代码 `hema-foundation` 与 `DinoBloom` 源码 | `od.py`、`v4_views.py`、`v4_stain_text_policy.py`、`DECISION.md`、`custom.yaml`、`ssl_meta_arch.py` | 确认 `hema-foundation` 的 Rank-2 经验 OD + active-set NNLS + 残差保留 + Gram 行列式护栏可直接解决 R001 3-基底 SNMF 坍缩毒图问题，并据此升级为非对称原色 Teacher 方案；同时核实 `DinoBloom` 仓库 `custom.yaml` 的 100k 调度、`local_crops_number: 1` 分母与 GaussianBlur 反转细节，避免直接照搬引入隐性 bug。 |

---

## 和线索库的关系

当前 `research/LINES.md` 暂无已挑入的线索（R001 的 O1–O7 尚待研究员在看板筛选），因此无冲突条目。本轮方案完全基于 R001 已核实的事实结果（`R001/results.md`）与本轮顶会原文精读独立构思；待 R002 跑完并与 R001 线索合并后，若“非对称物理染色（`M1`）+ 密集空间锚定（`M2`/`M3`）+ 满秩编码率目标（`M4`）”中至少两条各自带来正收益，极有希望在 R003 形成 1+1>2 的完整血细胞预训练新方法。
