---
name: diagnose-failures
description: Find systematic failure modes of reproduced strong baselines by per-sample slicing (bootstrap CIs, multi-baseline agreement, worst-case overlap), visual review of bad cases, and interrogation of the implicit assumptions behind them. Use after at least one baseline passes `rh gate baseline`, when asked "where does the baseline fail / what is the pain point", or before proposing any idea. Produces OBS records (systematic only when ≥2 baselines fail the same way) and assumption-challenging hypotheses.
---

# diagnose-failures：痛点不是想出来的，是从强 Baseline 的失败里挖出来的

> 好 Idea 的起点通常是一个具体而反常的观察：ResNet 起于“更深的普通网络连训练误差都更高”，
> Focal Loss 起于“单阶段检测器训练时被海量简单负样本淹没”，暗通道先验起于对大量无雾图像的统计。
> 本 Skill 的目标：用数据说出**“现有强方法在哪类样本上、为什么系统性地失败”**。

## 0. 前置

- 至少 1 个（强烈建议 ≥2 个不同家族的）Baseline 通过 `rh gate baseline <name>`。
  在未对齐的 Baseline 上做诊断，得到的多半是你自己的配置 bug。
- `$SKILL_DIR` 指本 SKILL.md 所在目录（脚本在 `$SKILL_DIR/scripts/`）。

## 1. 导出逐样本结果（不是只看平均数）

让 Sol 写一个评测导出脚本（任务需人类批准），对每个 Baseline 输出**逐样本**表：

```
id, dice, hd95, <属性1>, <属性2>, ...
case_001, 0.91, 3.2, lesion_volume_ml=12.4, vendor=GE, spacing_z=5.0, n_components=1, ...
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

```bash
python3 "$SKILL_DIR/scripts/slice_report.py" \
  --input nnunet=experiments/EXP-006-*/per_case.csv --input swinunetr=experiments/EXP-007-*/per_case.csv \
  --metric dice --by lesion_volume_ml:bins=0.5,2,10 --by vendor --by spacing_z:q=3 \
  --exp nnunet=EXP-006 --exp swinunetr=EXP-007 \
  --out research/diagnosis/slices_dice.md --json research/diagnosis/slices_dice.json
```

读报告的方式：

| 看什么 | 含义 |
|---|---|
| 🔴 + **系统性** | ≥2 个 Baseline 在同一切片显著更差（切片 vs 其余样本，95% CI 不跨 0）→ 候选痛点 |
| 只有一个模型 🔴 | 方法特有的缺陷，通常不够做论文主线（但可能是消融材料） |
| 最差样本 Jaccard ≫ 随机水平 | 困难来自数据本身；去看共同最差样本有什么共同点 |
| 最差样本重叠≈随机 | 失败是各方法自己的事，别急着说“系统性” |
| 样本少 | 不下结论；必要时扩充数据或合并切片 |

对 `lower-better` 指标（HD95 等）脚本会自动反向；也可 `--lower-better` 显式指定。
同一个指标至少换一种口径复核（例如 Dice 与 HD95/检出率），**排除指标本身的伪影**：
极小目标上 Dice 天然不稳定，“小目标 Dice 低”可能部分是指标问题，而不全是方法问题。

## 3. 看图（不可省略）

- 对每个候选切片，取 5–10 个最差样本、2–3 个最好样本，**并排**看图像/标签/各 Baseline 预测。
- 登记图和坏例：`rh exp metrics EXP-006 --figure research/diagnosis/fig_small.png --badcase case_017`。
- 问：失败的形态是什么（漏检？边界偏移？假阳性？碎片化？）——不同形态指向不同机制。
- 请 Carbon 一起看（只读）：

```bash
rh call agy --tier agy_brain --purpose diagnose --files research/diagnosis/slices_dice.md \
  --prompt "根据切片报告与坏例描述，列出失败形态与 3 个候选解释；每个解释给出一个不训练就能检验的统计量"
```

## 4. 登记现象 OBS

报告末尾会给出建议命令；**人工看图确认后**再执行，例如：

```bash
rh obs new --title "<2ml 病灶上 Dice 系统性偏低" --baselines nnunet,swinunetr --exps EXP-006,EXP-007 \
  --slice "lesion_volume_ml<2" --metric dice --effect "gap -0.26 [-0.28,-0.24] / -0.20 [-0.21,-0.18]" \
  --systematic --confidence medium
```

- `--systematic` 只在 ≥2 个 Baseline 同向失效时使用（`rh status` 的“诊断”阶段以此为准）。
- 单个 Baseline 的失败也记 OBS，但不加 `--systematic`。

## 5. 追问隐含假设 → 可检验的假设 H

对每个系统性 OBS，按 `references/assumption_interrogation.md` 追问：
**现有方法默认了什么，而这个假设在失败切片上不成立？** 然后把它写成可证伪的假设：

```bash
rh hyp new --title "下采样导致 <2ml 病灶在瓶颈层特征中消失" --motivated-by OBS-002 \
  --assumption "编码器多次 stride-2 下采样后，小结构仍有足够的有效感受野与响应" \
  --stat "各层特征图中病灶区域响应能量 / 背景能量，按病灶体积分组" \
  --support "<2ml 组在第 3 层后比值降至背景水平" --refute "各体积组比值无显著差异"
```

判据先写死，再做实验（`probe-loop` 负责验证）。一级假设被支持后继续追问下一级“为什么”，
直到碰到一个可统计验证的规律（见参考文件里的“一直问为什么”阶梯）；停在第一级的解释通常只能做出平庸的方法。

## 6. Astra 审诊断（防假痛点）

```bash
rh call codex --tier codex_critic --purpose review --files research/diagnosis/slices_dice.md research/observations \
  --prompt "审查这些 OBS 是否可能是配置漂移、评测口径、数据泄漏或指标伪影造成的假痛点；按 fatal/major/minor 列出"
```

## 完成标准

- [ ] 逐样本结果与切片报告在 `research/diagnosis/`，导出实验已 `rh exp close`
- [ ] 至少一个 `systematic` 的 OBS，且已人工看图确认、经 Astra 审查
- [ ] 每个系统性 OBS 至少对应一个带判据的假设 H → 进入 `probe-loop`
- [ ] 若没有系统性失败：如实记录（这本身是信息），回到 `slicing_guide` 增加属性，或与人类讨论换问题
