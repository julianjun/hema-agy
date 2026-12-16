---
name: baseline-scout
description: Choose 2–3 strong, reproducible baselines for the project task and record the choice as a human decision. Use at the start of a project, when the current baseline looks weak or outdated, or when a reviewer could say "you did not compare with X". Scores candidates on venue/recency, official code health, protocol match and compute cost; writes research/baselines/SCOUT.md.
---

# baseline-scout：选对对手，比设计方法更重要

> 何恺明组的习惯：新方向先花大量时间把最强的方法复现到位；复现不出原文数字的设定宁可放弃。
> 弱 Baseline 上的“提升”和在弱 Baseline 上诊断出的“痛点”，都会在审稿时塌掉。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 1. 列候选（不少于 5 个，再收敛到 2–3 个）

```bash
rh lit search --route same-track -q "<任务> <数据集>" -q "<任务> state of the art" --since 2023
rh lit search --route same-track -q "<任务> benchmark" -q "<数据集> leaderboard"
```

最省力的起点：`rh web build --mode baselines --topic "<任务>"`，让网页版 GPT 读完近年工作，
带回代码链接、数据集与指标数字（见 `web-research`），入库后 `rh web reading` 的“🎯 Baseline 候选”就是初筛名单。
人类要亲自精读最终入选的 2–3 篇。

候选来源：近两年顶会/顶刊的 SOTA、领域公认的“默认强基线”（例如医学分割里的 nnU-Net 类自配置方法）、
数据集官方 benchmark 里的前列方法、审稿人最可能点名的方法。

## 2. 逐个打分（写进 `research/baselines/SCOUT.md`）

| 维度 | 怎么查 | 分值 |
|---|---|---|
| 强度 | 论文报告的指标与我们数据集/协议的接近程度；是否顶会/顶刊（`rh lit` 的 top/oral 标记） | 0–3 |
| 代码健康度 | 官方仓库是否存在、最近维护、issue 中是否有“复现不上”、是否提供训练脚本和权重 | 0–3 |
| 协议一致性 | 数据划分、预处理、评测口径能否与我们对齐（不能对齐 → 风险） | 0–2 |
| 算力成本 | 单次训练 GPU·小时，是否在 `project.md` 的 compute 范围内 | 0–2 |
| 互补性 | 和其它候选架构是否不同（不同家族的 baseline 同时失败，才说明痛点是“系统性”的） | 0–2 |

代码健康度请 Astra 只读评估（不用下载到 baselines/ 之前就能看 README/issue 的，也可由人类提供链接）：

```bash
rh handoff codex --goal "查阅 research/baselines/SCOUT.md。逐个评估候选 Baseline 的代码健康度与协议可对齐性；指出哪些论文数字可能依赖额外技巧（TTA、集成、额外数据）"
```

## 3. 推荐与人类拍板

选 2–3 个：**至少一个公认最强的**、**至少两个来自不同方法家族**（例如 CNN 系与 Transformer 系），
避免只选“容易被超过的”。然后：

```bash
rh decide new --title "选定主 Baseline" --question "以哪 2–3 个方法作为复现与诊断对象？" \
  --option "A+B" --option "A+C" --recommend "A+B" --related "L001,L002"
```

决策由人类 `rh decide resolve D00x --option …` 拍板后，为每个入选方法建立目录：

```
baselines/<name>/                      # 官方代码（git clone 到这里；只读）
research/baselines/<name>/              # 我们的记录：config_alignment.md、repro.md
```

## SCOUT.md 模板

```markdown
# Baseline 侦察（日期）
## 候选
| 方法 | 出处(会议/年) | 报告指标 | 代码 | 强度 | 代码健康 | 协议 | 算力 | 互补 | 总分 | 备注 |
## 推荐与理由
## 风险（论文数字可能依赖的额外技巧、协议差异）
## 人类决策：D00x
```

## 反模式

- 只选一个 Baseline（无法判断失败是方法特有还是系统性的）；
- 选“论文里好超过”的旧方法当主对手；
- 用别人论文表格里抄来的数字代替复现（数字来源不可控，诊断也无从谈起）。

## 完成标准

- [ ] `research/baselines/SCOUT.md` 有 ≥5 个候选的打分与理由
- [ ] 主 Baseline 选择已作为决策 D 由人类拍板
- [ ] 入选方法的代码已放入 `baselines/<name>/`，下一步进入 `baseline-audit`
