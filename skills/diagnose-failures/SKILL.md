---
name: diagnose-failures
description: Find systematic failure modes of reproduced strong baselines by per-sample slicing (bootstrap CIs, multi-baseline agreement, worst-case overlap), visual review of bad cases, and interrogation of the implicit assumptions behind them. Use after at least one baseline passes `rh gate baseline`, when asked "where does the baseline fail / what is the pain point", or before proposing any idea. Produces OBS records (systematic only when ≥2 baselines fail the same way) and assumption-challenging hypotheses.
---

# diagnose-failures · 找到值得追问的差异

人类问“自己再往下问、为什么、有哪些反常现象、怎么找坏例子”也用本技能。未做实验可从一条 N 笔记或 WR 已保留的惯例提出待测问题，先跳到第 5 节。没有观察就写“待测”，不要默认失败。只有在做模型对比时才检查复现门槛。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

> 和漏斗的关系：还没有明确失败、只想“在 baseline 上到处看看”时用 `explore`（无假设探索）。本技能是它的深挖工具：
> 切片与坏例确认后，除了登记 OBS，还要把值得研究员看的现象记成 `rh finding new --exp EXP-xxx …`
> （只写预期 vs 观察与量级，不写下一步）。研究员标红或升为痛点后，才进入 `pain-gate`。

## 0. 前置

- 至少 1 个（强烈建议 ≥2 个不同家族的）Baseline 通过 `rh gate baseline <name>`。
  在未对齐的 Baseline 上做诊断，得到的多半是你自己的配置 bug。
- `$SKILL_DIR` 指本 SKILL.md 所在目录（脚本在 `$SKILL_DIR/scripts/`）。

## 1. 导出逐样本结果（不是只看平均数）

让 Sol 写一个评测导出脚本（任务需人类批准），对每个 Baseline 输出**逐样本**表：

```
id,dice,hd95,lesion_volume_ml,vendor,spacing_z,n_components
case_001,0.91,3.2,12.4,GE,5.0,1
```

```bash
rh task new --title "导出逐病例指标与属性" --owner codex_coder --write-scope "scripts/eval_export.py" \
  --accept "每个 Baseline 一份 CSV：id+指标+属性；属性从图像/标签/元数据计算，不手填"
rh exp new --title "nnunet 逐病例导出" --kind diagnosis --baseline nnunet \
  --purpose "得到逐病例 dice/hd95 与属性，用于切片诊断" -- python scripts/eval_export.py --model nnunet
```

属性选什么（这一步决定能不能发现痛点）见 `references/slicing_guide.md`。
**先列出要切的属性再看结果**，避免看到结果后挑切片讲故事。

## 2. 切片统计

用账本里的真实目录和编号替换示例。连续分数看尾部，边界并列全部保留。逐样本对错用 `--binary --higher-better`（1 表示正确），或 `--binary --lower-better`（1 表示错误），直接取全部错误。二元结果同时看分组错误数。罕见事件和全对全错时，普通均值重采样区间可能退化，另做适合比例的区间或配对检验。

```bash
python3 "$SKILL_DIR/scripts/slice_report.py" \
  --input nnunet=experiments/EXP-006-nnunet/per_case.csv --input swinunetr=experiments/EXP-007-swinunetr/per_case.csv \
  --metric dice --by lesion_volume_ml:bins=0.5,2,10 --by vendor --by spacing_z:q=3 \
  --exp nnunet=EXP-006 --exp swinunetr=EXP-007 \
  --out research/diagnosis/slices_dice.md --json research/diagnosis/slices_dice.json
```

读报告的方式：

| 看什么 | 含义 |
|---|---|
| 🔴 + **系统性** | ≥2 个 Baseline 在同一切片显著更差（切片 vs 其余样本，95% CI 不跨 0）→ 候选痛点 |
| 只有一个模型 🔴 | 先核对实现，再找为何一种方法能避开的条件。分歧可能直接揭示机制 |
| 重叠数高于独立随机参照 | 排查共享数据、标签、代码、骨干和指标。按类别与难度匹配，再查共同前提 |
| 重叠数接近独立随机参照 | 仍可能在同类场景失效。区分切片均值、同一批样本和同一机制三种主张 |
| 样本少 | 不下结论；必要时扩充数据或合并切片 |

对 `lower-better` 指标（HD95 等）脚本会自动反向；也可 `--lower-better` 显式指定。
同一个指标至少换一种口径复核（例如 Dice 与 HD95/检出率），**排除指标本身的伪影**：
极小目标上 Dice 天然不稳定，“小目标 Dice 低”可能部分是指标问题，而不全是方法问题。

## 3. 从对照样本走到最小解释

1. 先看数据泄漏、近重复、标签映射、缺失率、预处理及指标分母。按患者、场景或视频等独立单位分析。相同病例多张图先按独立单位汇总，或另做分组重采样。锁住测试集，用验证或探索集找规律。
2. 总体差异按“构成差异 / 同条件内差异”拆开。报告每格样本量、绝对差、相对风险和区间中适用的量。先单因素，再固定类别或采集条件做匹配对照，寻找总体与分组方向相反的情形。小格和事后多重比较只产生线索。
3. 看脚本返回的 `warnings`、`review.shared`、`review.disagreement`、`review.controls`。这是本地复查清单。尾部并列不强拆，低分不自动等于预测错误。对二元指标用错误集合和类条件混淆率。共同输入、同源骨干、同一标签和同一评价器都可能产生共同失败。
4. 先盲看随机锚点，再对照共同失败、模型间胜负反转、同条件成功、临界和反常好例。逐例记匿名编号、真值可信度、形态、可能混杂和一条反例。看图结论要回到全量统计。非视觉任务并排看输入、真值、输出和误差轨迹。
5. 若仍有异常，按输入 → 中间表征 → 输出 → 评价逐段替换或冻结，先找首次分叉的位置。训练问题比较早中晚轨迹。梯度或注意力可定位线索，不直接证明因果。不要一次改多个条件。

### 逐例核对

- 对每个候选切片，取 5–10 个最差样本、2–3 个最好样本，**并排**看图像/标签/各 Baseline 预测。
- 登记图和坏例：`rh exp metrics EXP-006 --figure research/diagnosis/fig_small.png --badcase case_017`。
- 问：失败的形态是什么（漏检？边界偏移？假阳性？碎片化？）——不同形态指向不同机制。
- 请 Carbon 一起看（只读）：

```bash
rh handoff agy --goal "查阅 research/diagnosis/slices_dice.md。根据切片报告与坏例描述，列出失败形态与 3 个候选解释；每个解释给出一个不训练就能检验的统计量"
```

## 4. 登记现象 OBS

报告末尾会给出建议命令；**人工看图确认后**再执行，例如：

```bash
rh obs new --title "<2ml 病灶上 Dice 系统性偏低" --baselines nnunet,swinunetr --exps EXP-006,EXP-007 \
  --slice "lesion_volume_ml<2" --metric dice --effect "gap -0.26 [-0.28,-0.24] / -0.20 [-0.21,-0.18]" \
  --systematic --confidence medium
```

- `--systematic` 只在 ≥2 个 Baseline 同向失效时使用。其他可复核观察也能独立登记和确认。
- 单个 Baseline 的失败也记 OBS，但不加 `--systematic`。

## 5. 人类和 AI 一起追问

只要建议时在对话里展示。要求整理候选时，用 `rh why new`，优先从已有证据中找 1–3 条能改变判断的问题。先读 `rh why tree` 避免重复。按情形选择 anomaly（分歧）、practice（惯例）、success（意外成功）、boundary（边界）、measurement（评测）、transfer（类比）、curiosity（人类疑问）。`--from` 接受已有 N、WR、OBS、H、EXP、Q、I 等编号，用逗号分隔。文献注明文章和原文位置。每个问题能否给出不同预测，比问了多少层更重要。

示例仅演示格式，编号、现象、预算一律替换。预期来自哪条依据、原表或谁的直觉要说清楚。

```bash
rh why new --title "为何远帧增多时快速目标反而更难追踪？" --from OBS-002 --route anomaly \
  --expected "按运动连续性，历史上下文有助定位" --observed "验证集快速组加帧后误差增大，见 OBS-002" \
  --explain "过时信息干扰当前预测" --rival "输入长度改变了归一化" \
  --test "帧数不变，替换远帧为匹配近帧。前者预期快速组改善，后者预期不变。慢速组作对照" --cost "离线推理约 15 分钟"
rh why tree
```

给研究者说明“为什么先查它、什么结果会让我们停”。有多条可选时可用 `rh decide new --title "先追哪条" --option Q001 --option Q002 --option 暂缓 --related Q001,Q002 --no-blocking`。普通选择允许人类口头确认，重大决策另走正式 D 流程。选定后记录依据，其他问题保留。下面仅在确有相应选择后使用。

```bash
rh why set Q001 --status exploring --log "记录选择来源和理由"
rh hyp new --title "过时的历史信息使快速组定位偏移" --motivated-by Q001,OBS-002 \
  --stat "快速与慢速组配对误差变化之差" --support "预定义置信区间超过实用阈值" --refute "区间落入预定义等效带"
```

跑之前把实用阈值、误差方向与不确定区域写具体，做不到就先查噪声量级。移交 `probe-loop`。

## 6. Astra 审诊断（防假痛点）

```bash
rh handoff codex --goal "查阅 research/diagnosis/slices_dice.md research/observations。审查这些 OBS 是否可能是配置漂移、评测口径、数据泄漏或指标伪影造成的假痛点；按 fatal/major/minor 列出"
```

## 完成标准

- [ ] 逐样本结果与切片报告在 `research/diagnosis/`，导出实验已 `rh exp close`
- [ ] 候选有证据编号、可复核的正反例、不同预测和成本。只有一个基线的现象也保留，不标系统性。
- [ ] 未发现异常时如实报告探索范围和检测能力。不要反复切分直到偶然显著。
- [ ] 分开说明已核实、候选和尚待审阅。等待人类选定要验证的分支。
