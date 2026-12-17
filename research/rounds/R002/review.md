---
round: R002
author: codex
via: recovered verbatim from .lab/calls/20261218-012347-codex-review-R002/last.md
at: 2026-12-18 01:48
---
# R002 审稿

## 值得做的地方

**研究员要求的五个续训模型都安排到了。建议保留这五组对照，开跑前先修正三处会影响结果可信度的问题。**

- `B0` 与四个变体共用初始化、抽样顺序和几何裁剪，能把预训练数据差异排除在主要比较之外。
- `M1` 同时检查抗偏色和诊断颜色保留，抓住了研究员最关心的矛盾。
- `M2` 对 TIPSv2 的理解基本准确。保留完整 EMA 教师、掩码和纯视觉训练框架，符合研究员要求的单点改动。
- `M3` 与 `M4` 分别针对空间表征和训练目标，确实有原文实验依据。提前安排 200 步冒烟及检查点曲线，也有助于区分训练失败和方法失效。

## 逐卡核实

论文数字均为作者报告，仅供参考。本次联网查到了 DinoBloom、TIPSv2、SimDINO 和 DINOv3 的官方仓库，并核对了相关实现。直接访问 arXiv 和 `lab lit verify` 未成功，论文实验部分使用服务器已保存的原文 PDF 和全文核读，未把检索接口无响应当成论文不存在。

### 全轮 · 数据、初始化与预算

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E1–E3 | 13 源合计 100,030 张 | ✓ 逐项相加正确。Warty Pig 的 285 张中只有 278 种不同像素内容，去重后合计上限相应降至 100,023 张 | 本机 `runs/_dedup/*/pixels.tsv`、`warty-pig/exact.json` |
| E1–E3 | 原版 DinoBloom 11 源加两个补位源 | ✓ 属于本地调整版。论文共 13 个队列，Acevedo 留作外测。Warty Pig、LISC 等本地版本与原文不同 | [DinoBloom](https://arxiv.org/pdf/2404.05022) 第 2–3 节、[官方仓库](https://github.com/marrlab/DinoBloom) |
| E1–E3 | 通用 DINOv2-S/14 权重可用 | ✓ 权重存在，约 85 MiB。R001 已严格加载，224 输入输出 384 维 CLS，448 输入得到 32×32 个 patch | `../hema-foundation/models/dinov2/small/model.safetensors`、`exp/R001/encoder.py`、R001 `124033-encoder/log.txt` |
| E1–E3 | 4,000 步、batch 256，约 10.24 遍 | ✓ 每模型 1,024,000 次抽样。原文 DinoBloom-S 总 batch 1,216，4,000 步约遍历其训练集 10 次，换算量级合理 | DinoBloom 表 1、第 3 节 |
| E1–E3 | 4 张 3090，当前 GPU 0/1 各剩约 19 GiB | ? `/proc/driver/nvidia/gpus/` 确认四张 RTX 3090。当前审稿环境的 `nvidia-smi` 无法连接驱动，无法复核实时余量 | `./bin/lab resources`、`/proc/driver/nvidia/gpus/*/information` |
| E1–E4 | 全部工作 5.5–6.5 小时完成 | ? 尚无同配方实测。旧项目有同骨干训练速度记录，但使用两卡和不同损失，不能据此保证本轮单卡速度 | `../hema-foundation/experiments/2026-11-09_hema_dino_v2_design/methods_v4/runs/P0/completion.json` |

### E1 · 基线与非对称染色

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E1 | DinoBloom 从 DINOv2 续训，关闭局部裁剪损失，4k–8k 步达到峰值 | ✓ 原文明确报告。4k–8k 是观察到的峰值区间，未规定必须在 4k 步结束 | DinoBloom 第 3 节、表 1 |
| E1 | 官方配置为 100k 步、10k warmup、两个独立原型头 | ✓ 当前 `custom.yaml` 为 200×500 步、20×500 步预热，`separate_head: true`，默认原型数 65,536 | [DinoBloom 官方代码](https://github.com/marrlab/DinoBloom)、本机 `dinov2/configs/train/custom.yaml`、`ssl_default_config.yaml` |
| E1 | local=1 影响全局损失分母，模糊概率反转 | ✓ 全局损失分母为 2+2，局部损失没有累计。模糊包装器实际传入 `1-p`。Solarize 仅用于第二个全局视图 | `dinov2/train/ssl_meta_arch.py`、`data/augmentations.py`、`data/transforms.py` |
| E1 | B0 是默认 DinoBloom 配方 | ✗ 已主动改变损失归一化、模糊概率、学习率和 EMA 调度。应称为本轮适配版基线 | 方案 E1 第 2 步与上述代码对照 |
| E1 | Rank-2 OD、NNLS、残差保留、50 步更新和行列式护栏 | ✓ 本机旧实现确实如此，还会先匹配两个染色基底的列顺序，再进行插值 | `../hema-foundation/src/hema_pretrain/od.py` 第 8–58 行 |
| E1 | Rank-2 拟合成功率可望超过 98% | ✓ 有相近的本机依据。旧项目另一批 29 来源、16,384 张图全部通过 Rank-2 有效性检查。只能支持拟合成功率预期 | 旧项目 `methods_v4/fresh_stain/source_coverage_and_timing.json` |
| E1 | 非对称增强和少量灰度化有论文支持 | ✓ Asymmetry 的弱 target 增强使线性分类 65.8→67.2。Kang 的病理消融支持灰度化。两篇均未验证本轮非对称 OD 配方 | [Asymmetry](https://openaccess.thecvf.com/content/CVPR2022/html/Wang_On_the_Importance_of_Asymmetry_for_Siamese_Representation_Learning_CVPR_2022_paper.html) §4.3、[Kang 等](https://arxiv.org/abs/2212.04690) 表 7 |
| E1 | 默认抖动越界 35.15%，含 AML 混合越界 62.67%，Solarize 翻转 84.5% | ✓ 数字正确。全部物理混合的越界率其实是 22.91%，62.67% 仅对应含 AML 的 1,417 张子组。84.53% 专指 Solarize 后核与胞质色相数值顺序翻转 | [R001 结果](../R001/results.md) 表 3-2 |
| E1 | 分类提升 5–15 点，分割下降 2–6 点 | ✓ 作为探索预期有依据。R001 六模型共同任务中，DINOv2-S→DinoBloom-S 的全量分类为 58.25→70.96，跨库分割为 74.67→69.96 | R001 表 4-1，固定划分 |
| E1 | M1 越界低于 10%、翻转低于 5%、跨域改善 2–8 点 | ? 尚无本轮配方的直接实证。行列式护栏能筛出数值退化，不能保证重染图具有真实诊断色彩 | `od.py`、R001 表 3-2、[Stain Mix-Up](https://doi.org/10.1007/978-3-030-87199-4_11) §2–3 |

### E2 · iBOT++

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E2 | iBOT++ 保留 student 掩码，让全部 patch 对齐完整 teacher 的同位置分布 | ✓ 原文式(2)到式(3)就是这一处改变。没有额外的 visible 专用目标 | [TIPSv2](https://arxiv.org/pdf/2604.12012) §3.3、图 2、[官方仓库](https://github.com/google-deepmind/tips) |
| E2 | ADE150 3.5→17.6、ImageNet k-NN 83.2→84.4、VOC 82.8→82.5 | ✓ 原文表 4 数字一致。使用 224 输入、100k 步图文预训练 | TIPSv2 表 4 |
| E2 | 保留原文完整 EMA、Sinkhorn 和 0.5 掩码采样 | ✓ 作为本轮移植定义合理。原文实际采用 75% masking、EMA centering，Head-only EMA 还有图文对比损失支撑 | TIPSv2 §3.4、附表 12、附录 A.9 |
| E2 | 本轮首次在血细胞续训中检验全部 patch 监督 | ✗ 旧项目 `P0` 已对有效位置的 masked 和 visible patch 同时计算交叉熵。第 768 步两部分损失和分别为 247,856.91 和 244,943.91。旧实验还有其他目标，未形成这里的干净单项对照 | `../hema-foundation/src/hema_pretrain/v4_model.py` 第 180–207 行、`v4_train.py` 第 160–179 行、旧项目 `methods_v4/runs/P0/learning.jsonl` |
| E2 | patch head 计算量增加约 2–3 倍 | ✗ 按选中视图平均遮挡 30% 估算，全位置监督约为原来的 3.33 倍。若扩展到所有视图，约为 6.67 倍。实际取决于掩码生成结果 | DinoBloom `data/collate.py` 第 24–50 行 |
| E2 | 分割提升 1.5–4.5 mIoU | ? 可以作为假设。原文最接近这里的 VOC 线性分割反而下降 0.3 点，没有纯视觉血细胞定量保证 | TIPSv2 表 4 |

### E3 · Gram Anchoring 与 SimDINOv2

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E3 | DINOv3 发现分类与密集特征走势分离，patch 与 CLS 相似度升高 | ✓ 原文观察一致。作者还专门区分了局部一致性退化和高范数异常 token | [DINOv3](https://arxiv.org/pdf/2508.10104) §4.1、图 5–6 |
| E3 | Gram 矩阵比较归一化 patch 间关系，原文权重 2，每 10k 步刷新教师 | ✓ 原文 1M 步后引入，附录 B 说明最多刷新三次。官方实现使用均方误差 | DINOv3 §4.2、附录 B、[GramLoss](https://github.com/facebookresearch/dinov3/blob/main/dinov3/loss/gram_loss.py) |
| E3 | M3 只多一个冻结教师前向 | ✗ B0 的 student 全局视图有掩码，M3 要求两个未掩码 student 全局视图。按方案实施，还需要额外的 student 前向和反向 | DinoBloom `ssl_meta_arch.py`、[DINOv3 训练实现](https://github.com/facebookresearch/dinov3/blob/main/dinov3/train/ssl_meta_arch.py) |
| E3 | SimDINOv2 保留三层 MLP、2048 隐层、256 输出，移除原型层等 | ✓ 论文和作者配置都支持。两个原型头最后一层合计 33,554,432 个权重，方案计算正确 | [SimDINO](https://arxiv.org/pdf/2502.10385) §3.1、[官方配置](https://github.com/RobinWu218/SimDINO/blob/main/simdinov2/configs/simdino_config.yaml) |
| E3 | M4 严格按照 Algorithm 2 | ✗ 论文算法按全局视图分别计算二阶矩，patch 项按全部位置求均值并乘掩码。当前卡片的协方差、掩码分母和跨视图配对尚未明确。官方实现还有不同的缩放约定 | SimDINO 式(17)、Algorithm 2、[MCRLoss](https://github.com/RobinWu218/SimDINO/blob/main/simdinov2/loss/dino_clstoken_loss.py) |
| E3 | ImageNet linear 77.2→79.7，ADE20K 32.5→36.9 | ✓ ViT-B/16、100 轮的数值准确。原文使用 10 个局部视图和 2 个全局视图 | SimDINO 表 1、表 3、附录 E |
| E3 | NeCo 支持采用更高的头学习率 | ✓ 原文 DINOv2 骨干为 \(10^{-6}\)，投影头为 \(10^{-4}\)。本轮 5 倍倍率是自行选定 | [NeCo](https://arxiv.org/pdf/2408.11054) 附录 A.1 |
| E3 | Virchow2 支持去 Solarize、质疑 KoLeo | ✓ 有相关消融和梯度分析。但最终 Virchow2 仍使用 Solarize，Virchow2G 才关闭，收益依赖任务 | [Virchow2](https://arxiv.org/pdf/2408.00738) §3、§5、附表 A5–A8 |
| E3 | M3 分割提升 3–7 点，M4 提速 15%–25%，倒挂收窄 3–8 点 | ? 属于本轮假设。上述论文未报告这些血细胞续训指标，速度还取决于跨微批统计的实现 | DINOv3 §4、SimDINO §3、NeCo 附录 A.1 |

### E4 · 统一评测与机制诊断

| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E4 | DinoBloom-S 跨库 1-NN 反超 linear 9.41 点 | ✓ 六库 30 个方向，linear 69.981，1-NN 79.390，差值 9.409 点 | R001 E1 结果表、`exp/R001/matrix.py` |
| E4 | DinoBloom-S 域内分类 70.96%、5-shot 65.73% | ✗ 数字本身正确，但均为 12 项共同分类任务的均值。单独重算 BMC、MLL23、AML-Matek、Raabin 四库全量线性分类为 **75.40%** | R001 `185003-summary/summary.csv`、`radar.csv` |
| E4 | 四库三类分割可以直接比较 74.67%、69.96%、79.40% | ✗ 这三个数字来自 28 个方向，包含另外 16 个二类分割方向。四库三类的实测均值见下表 | R001 `185003-summary/summary.csv`、`exp/R001/dense.py` |
| E4 | 强偏色让 DinoBloom-S 分割下降 21.98 点，漂移 0.208 | ✓ 对应 WBCAtt+ 的 `jitter_2.0`，下降 21.978 点，漂移 0.20762。AML 远端模板自身只下降 0.504 点 | R001 表 2-2 |
| E4 | WBCAtt+ 有指定的五项颜色和形态属性 | ✓ 已读取实际 CSV 表头，并用图名与 R001 去重清单连接，10,292 条全部匹配 | `wbcatt_plus/raw/wbcattplus-main.zip` 内的 `pbc_attr_v1_ccrop_all.csv` |
| E4 | WBCAtt+ 官方 train 可直接训练属性头 | ✗ 官方名单有 4 组训练与测试完全重复、2 组验证与测试完全重复 | `runs/_dedup/wbcatt-plus/cross-partition.json` |
| E4 | SSLSeg D1/D2 已有独立验证折 | ✗ 固定名单只有 210/90、70/30 两划分。R001 探针从训练集内部按母图临时留出 12% | R001 `D1.json`、`D2.json`、`exp/R001/probe.py` 第 10–24 行 |
| E4 | 九个模型全部诊断可以零重复计算 | ✗ R001 分割脚本只在内存保留 patch 特征，完成后释放。新增加的属性头和部分几何统计没有现成结果 | `exp/R001/dense.py` 第 24–32、138–182 行及实际输出目录 |
| E4 | RedDino-S 分割 79.40% | ✓ 这是我们 R001 的 28 方向结果。RedDino 原文报告 1,250,781 个 patch、S 版 batch 512、2,000 步，主要依据红细胞分类选择配方 | [RedDino](https://arxiv.org/pdf/2508.08180) §3.1、图 2、R001 表 4-1 |

## 意见

### R1 [硬线] E4 的属性探针和选步验证需要明确隔离名单

- 涉及：E1、E2、E3、E4
- 依据：WBCAtt+ 官方训练与测试存在四组完全重复，验证与测试另有两组重复。BMC 在 R001 额外确认了两张与验证集近重复的训练图。SSLSeg D1 的 210 张训练图又被计划全部收入预训练，若直接从中取验证图，就不能满足方案自己承诺的预训练与开发集隔离。
- 建议怎么改：冻结统一母图清单，五个模型、OD 供体、所有探针和旧模型补评共用。
  1. WBCAtt+ 属性标注按 `img_name` 连接 R001 的 `WB.json`，使用 **6,165/1,028/3,099** 的去重划分。禁止直接读取官方 train 分表作为最终训练名单。
  2. BMC 除去原计划的坏图和重复图，再应用 `BMC_isolated.json`，隔离训练编号 `160681`、`38855`。
  3. SSLSeg 从训练侧按 R001 的母图规则固定开发子集。若参与预训练选步，D1 对应开发图同时排除出预训练池和供体池。D1 的 90 张、D2 的 30 张测试图始终留作终测。
  4. 写清验证综合分的组成、权重和并列处理。五组主表统一用 4,000 步，验证最优步单列记录，避免不同训练预算混入主比较。

### R2 [事实错误] E4 的分割任务清单和旧成绩分母对不上

- 涉及：E1、E2、E3、E4
- 依据：我从 `runs/R001/E4/20261217-185003-summary/summary.csv` 按 `mode=zero`、`head=full` 重算了两套均值，单位为含背景 mIoU 百分数。

| 模型 | 四库三类，12 方向 | 原雷达图，28 方向 |
|---|---:|---:|
| DINOv2-S | 68.13 | 74.67 |
| DinoBloom-S | 62.89 | 69.96 |
| RedDino-S | 75.23 | 79.40 |
| DINOv3-S | 70.73 | 75.30 |

原表另外 16 个方向来自四库与 NuClick、KRD-WBC 之间的双向二类分割。BM-Cells49 和 BBBC041Seg 没有跨库零样本分数。方案 E4 漏列了 KRD-WBC 和 BBBC041Seg，却保留了旧雷达图的全部比较目标。

- 建议怎么改：把 E4 数据栏补齐为 R001 已有的四库三类、NuClick 与 KRD-WBC 二类、BM-Cells49 与 BBBC041Seg 补充任务。原雷达图保持分类 12 项、分割全量及 5-shot 各 13 项、零样本 28 方向。另列四库三类 12 方向均值，使用上表左列作参照。若研究员只批准部分任务，旧模型也按相同子集重算，不能直接引用原均值。

### R3 [事实错误] M4 的编码率计算尚未落实到有效 batch，按普通梯度累积会改变训练目标

- 涉及：E3
- 依据：SimDINOv2 的 Algorithm 2 对每个全局视图分别计算 \(Z^\top Z/B\)。作者[公开配置](https://github.com/RobinWu218/SimDINO/blob/main/simdinov2/configs/simdino_config.yaml)还使用共享投影头、`expa_type: 1`，对应[训练实现](https://github.com/RobinWu218/SimDINO/blob/main/simdinov2/loss/dino_clstoken_loss.py)中的师生特征平均及独立缩放公式。

  当前方案每次实际前向只有 64 张。若每个微批单独计算编码率再累积梯度，中心化协方差的秩最多为 63。四次累积不会自动得到 256 张图的协方差。即使完整使用 256 张，256 维中心化协方差的秩也最多为 255，不能把满秩作为通过条件。

- 建议怎么改：在实验卡固定以下定义。
  1. 明确采用论文公式版还是作者代码版，注明本轮的头共享方式、CLS 配对、patch 配对和掩码损失分母。
  2. 若保留有效 batch 256 的承诺，按两个全局视图分别汇总 256 张的可求导统计量，再计算编码率。可以用重计算控制显存。冒烟时核对分批与整批的损失及梯度。
  3. 若实际使用 64 张统计，明确写成微批编码率版本，按实际统计样本数确定 \(\gamma\)。记录有效秩相对于理论上限的比例，条件数使用加过单位阵的矩阵。
  4. `M4` 独有的五倍头学习率会同时改变优化策略。要保留单点比较，就统一可比较投影层的学习率规则。若保留五倍倍率，结果归因于整套 M4 配方。

### R4 [建议] E2 的分块计算要保持完整的 Sinkhorn 归一化

- 涉及：E1、E2
- 依据：DinoBloom 的 `ibot_patch_loss.py` 按每张图实际掩码数加权，最后除以全部视图数。Sinkhorn 会在所有参与的 token 之间共同分配原型概率。若每块 1,024 个 token 单独运行 Sinkhorn，教师目标随分块方式变化。

  按微批 64、两个全局视图、50% 视图参与计算，M2 每次有 16,384 个受监督 token。仅一个完整的 \(16384\times65536\) 张量，bf16 就需要 **2 GiB**，float32 需要 **4 GiB**。简单分块后把所有计算图留到最后反传，仍有显存风险。

- 建议怎么改：固定 M2 只扩展被选中的掩码视图，明确与 B0 相同的图像级权重。分块计算投影，跨块汇总 Sinkhorn 所需统计量，使用重计算或等价的分块反传。冒烟阶段用小批量核对分块前后的目标分布、损失和梯度。B0 的 visible 监控单独计算，不改变其训练用的教师归一化。

### R5 [建议] M1 的颜色属性成绩不能单独证明诊断颜色得到保留

- 涉及：E1、E4
- 依据：我将实际 WBCAtt+ 属性 CSV 与去重后的训练名单连接，得到以下分布。

| 细胞类别 | 训练图数 | 最常见颗粒颜色 | 对应该颜色的图数 |
|---|---:|---|---:|
| 嗜碱性粒细胞 | 742 | purple | 742 |
| 嗜酸性粒细胞 | 1,875 | red | 1,875 |
| 淋巴细胞 | 736 | nil | 735 |
| 单核细胞 | 828 | nil | 826 |
| 中性粒细胞 | 1,984 | pink | 1,934 |

  仅按细胞类别取最常见颗粒颜色，就能对上训练集 **6,112/6,165 张，约 99.14%**。这是标签分布统计，未训练新模型。即使模型主要依靠形态区分细胞，也可能获得很好的颗粒颜色探针成绩。

- 建议怎么改：保留原有五项属性探针。将颗粒颜色、胞质颜色和已有的同图灰度、嗜酸色相旋转结果并排解读。对胞质颜色额外列出同一细胞类别内部的成绩。颗粒颜色探针高分只说明相关属性可被读出，不单独下“模型保住了诊断颜色”的结论。灰度图的色相不可计算，翻转率统计要报告有效分母。

### R6 [建议] 用冒烟实测重新计算过夜时间，补上未计入的工作

- 涉及：E1、E2、E3、E4
- 依据：
  - 旧项目 `P0/completion.json` 记录两张 3090、微批 32、有效 batch 192，更新耗时中位数 1.608 秒，单卡峰值已分配显存约 9.05 GiB。其训练目标和视图数量不同，只能作为本机参考。
  - 本轮 4,000 步若要求 2.5 小时完成，每步最多 **2.25 秒**。3 小时门槛对应 **2.70 秒/步**，包含四次梯度累积。
  - M3 的未掩码 student、M4 的跨微批编码率、B0 的 visible 监控均可能增加实际耗时。
  - R001 未保存全部逐位置 patch 特征。要画九模型的几何诊断图，旧模型也需要补提取相关样本。R001 的分割任务实际持续 214 分钟，包含更大的模型和 ResNet50，不能按原耗时直接套算本轮。
  - 当前 `DL` 环境未找到 `xformers`，原版 DinoBloom 的 `ssl_meta_arch.py` 会在导入时要求该依赖。已有 `hema-foundation/v4_model.py` 展示了使用 SDPA 和独立训练损失的可行实现。

- 建议怎么改：阶段 1 记录每个模型完整更新耗时的中位数、95 分位数、实际数据等待时间和峰值显存。按实际并行顺序估算最晚完成时间，包含 M4 完工后的评测，以及四个旧模型缺少的诊断材料。训练代码明确走 SDPA 兼容实现。统一放行规则为单项失败只停该项，其余已批准且通过冒烟的模型继续运行。

## 记为局限，不拦

- **E1**　Rank-2 是经验分解。没有化学标定证明 \(W\) 只编码医院因素、\(H\) 只编码生物信息。强制学生对齐原色教师也不能保证模型保留所有颜色信息。
- **E2**　TIPSv2 的图文预训练已有明确消融依据。纯视觉移植若失效，本轮只能确认该配方失效，无法据此证明文本监督是必要条件。
- **E3**　DINOv3 的 Gram 锚定来自大模型长训后的修复阶段。本轮从第零步启用原色冻结教师属于新的迁移设置。M4 同时去掉多个目标组件，单轮比较无法分别确定每个组件的作用。
- **E4**　有效秩、patch 与 CLS 相似度、线性头和近邻差距之间的相关性，可以支持机制假设。即使所有模型仍出现倒挂，也不能直接认定原因是域均值平移。R001 的强抖动结果同样不能直接归因于 patch 坍缩。
- **全轮**　探索使用一个预训练种子符合项目规则。无患者编号的公开库沿用既定划分。与发布版 DinoBloom、RedDino 的比较受预训练暴露、训练预算和数据版本影响，仅作外部参照。

## 顺手核实的事实

### 预训练池逐源核对

下表根据本机 `runs/_dedup/<数据集>/pixels.tsv`、R001 固定划分 JSON 和数据集笔记整理。13 个原始数据目录均存在。

| 来源 | 本机原始规模 | 已核实的可用范围 | 方案抽样量 |
|---|---:|---|---:|
| BMC | 171,374 | HF train 137,093，应用四项隔离后 137,089 | 38,000 |
| AML-Hehr | 81,214 | 189 人，按患者划分，隔离跨患者重复 | 22,000 |
| MLL23 | 41,621 | R001 train 33,297 | 14,000 |
| AML-Matek | 18,365 | R001 train 14,692 | 10,000 |
| Raabin-WBC | 37,569 | 官方训练裁剪 10,175，隔离后 10,172 | 10,172 |
| NuClick-WBC | 1,470 | 配齐掩膜并去重后 1,213 | 1,213 |
| Warty Pig | 285 | 去重后 278 | 285，按实得修正 |
| SSLSeg D1 | 300 | R001 train 210，需明确开发集隔离 | 210 |
| BCCD | 364 | 官方 train 205 | 205 |
| LISC | 257 | 官方 Train 180 | 180 |
| Aslan BCDD | 100 | 100 | 100 |
| Raabin Leukemia | 12,549 | 四类，容量充足 | 3,245 |
| KRD-WBC | 600 | R001 train 420，test 180 | 420 |

### 可以直接复用的隔离记录

| 用途 | 本机路径 |
|---|---|
| BMC 基础划分 | `runs/R001/E4/20261217-140002-parquet/BMC.json` |
| BMC 额外近重复隔离 | `runs/R001/E4/20261217-141450-embeddings/BMC_isolated.json` |
| MLL23、AML-Matek、Raabin、SSLSeg D2 | `runs/R001/E1/20261217-135710-shared/` |
| Acevedo 五类、WBCAtt+、KU、SSLSeg D1、Raabin 分割 | `runs/R001/E2/20261217-124533-rgb/` |
| KRD、NuClick、BM-Cells49、BBBC041Seg | `runs/R001/E4/20261217-140604-others/` |
| R001 全部旧成绩及任务分母 | `runs/R001/E4/20261217-185003-summary/` |

`research/datasets/_verdicts.json` 当前不存在，未查到研究员明确标记为不适合上述用途的数据集。WBCBench 仍须遵守个人授权限制，样图、逐样本记录和医学图像只保留在本机。

本次仅做只读核实和已有结果重算，未启动训练，未修改文件。