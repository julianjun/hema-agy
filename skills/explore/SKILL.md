---
name: explore
description: Hypothesis-free exploration on strong baselines to discover real pain points. Use when the researcher says "随便跑跑看有什么问题", "探索一下", "找找痛点", "baseline 跑通了然后呢", or when a new round of small diverse experiments is needed. Blind-first ideation, lens coverage from the playbook, external search for out-of-field analysis tools, pre-registered expectations, deep analysis of surprises, and findings without next steps for the human to curate.
---

# explore：无假设探索，从实验里撞出痛点

> 好 idea 多半来自实验里的“意外”，事先想不到。你的任务是**广而深地做小实验**，把和预期不一样的地方记成发现，
> 交给研究员标红或删除。不要急着提方法，不要替研究员决定下一步。原则见 docs/DESIGN_SOUL.md ①②③⑧。

## 开工前（静默）

```bash
rh status
rh constraint list
rh finding list
rh playbook coverage
```

读 `research/CONSTRAINTS.md`（算力、数据、选题范围是硬边界）、`research/HUMAN_FOCUS.md`（⭐ 优先，🗑 不碰）、
`research/lit/DOUBTS.md`（前人默认成立但没测过的前提：现成的靶子）。

## 一轮探索：五步

### 1. 先盲想（不看文献结论）
只看任务定义、数据、两个 baseline 的结果，写 15 个以上候选实验，标 `origin: blind`，存到本轮草稿
`scratch/explore/round-N.md`。问自己：数据是怎么产生的？测量过程哪里会引入与标签无关的信号？
真实使用时和评测时有什么不同？两代 baseline 共享了哪些没人质疑的设定？

### 2. 再看地图，补盲区
读 `research/lit/` 的版图与 DOUBTS.md，再写一批（`origin: lit`）。然后**逐个镜头家族**过一遍种子库：

```bash
rh playbook lenses
rh playbook search "来源 表征 捷径"
rh playbook show lens.site-signature
```

**库里没有不代表没有办法。** 至少做一次外部检索，专找**其他领域**分析同类问题的成熟工具（统计学、组学、
天文、遥感、语音、推荐系统、因果推断……）。有联网工具就自己查；没有就生成网页包交研究员转发：

```bash
rh web build --mode crossdomain --topic "用于量化表征中混杂来源信号的跨领域分析工具"
```

不确定的事实**去查，不要装作知道**。查到的新工具用 `rh playbook add` 记下（见“套路库增长”）。

### 3. 去重、两两比较、挑多样的
合并同一镜头、同一对照的候选。两两比较（信息量、成本、是否触犯约束），打乱顺序再比，不要一次性打分。
按镜头家族挑 5–8 个，**覆盖至少 4 个家族**，至少 1 个来自外部检索的新工具，至少 1 个针对 DOUBTS.md 的前提。
两个 baseline（如前一年与后一年的代表模型）都要跑，才能区分“某个实现的问题”和“领域没解决的问题”。

### 4. 写预期，送审，再跑
每个实验跑前写预期（数值大概多少），这是发现“意外”的唯一参照：

```bash
rh exp new --title "来源指纹：线性探针预测数据来源" --kind explore --purpose "检验冻结表征里是否含可读出的来源信号" --expect "来源预测准确率接近随机，最多高 10 个点" --lens lens.site-signature --why-human "看模型是不是记住了数据来自哪里" --how-brief "冻结两个 baseline，用线性探针分别预测来源和类别" -- python scripts/probe_source.py
```

整轮清单按 research-copilot 的派活流程用 `rh task plan` 送研究员批准（算力预算对照硬约束）。批准后再跑。

### 5. 深挖意外，记成发现
对每个偏离预期的结果，按 [references/deep_analysis.md](references/deep_analysis.md) 深挖：看原始样本、
做剂量-反应、做干预、换 baseline 复现、量化影响。**深挖完才记**：

```bash
rh finding new --title "两个 baseline 的表征都能以 0.93 准确率读出数据来源，远超预期" --exp EXP-012 --observed "来源探针 0.93，类别探针 0.88" --surprise "预期接近随机" --lens lens.site-signature --replicated "两个 baseline 同向" --magnitude "跨来源宏 F1 掉 15 个点" --salience high
```

- 发现只写事实、偏差、复现情况和还不能排除的解释。**不写下一步、不写建议**（系统会拒绝）。
- 不重要的也记，标 `--salience low`，看板会自动折叠。研究员删掉（🗑）的，不要换个说法重新提。
- 符合预期的结果在实验复盘里写一句即可，不记成发现。

## 套路库增长

学到新套路（尤其外部检索来的工具）：

```bash
rh playbook add --title "用 kBET 量化表征中的来源混杂" --kind tool --tags "批次效应,来源" --body-file scratch/explore/kbet.md --source "Büttner et al. Nature Methods 2019"
```

正文需含 `## 什么时候用`、`## 最小做法`、`## 看什么信号`。去掉领域名仍成立、能用于两类以上任务的，
确认有效后用 `rh playbook promote <id>` 升到本机通用库（自动做领域词检查）；否则留在本课题库。

## 不够深、不够巧的典型症状（自查）

- 只看总指标，没看原始样本和切片。
- 所有实验都是“换个模型/换个超参”，镜头家族只有 1–2 个。
- 解释只有一个，没有构造能区分两个解释的对照。
- 没有用过任何外领域的分析工具。
- 只在一个 baseline 上看到就下结论。

## 完成标准

- [ ] 本轮草稿里有盲想和文献两种来源的候选，并标了来源
- [ ] `rh playbook coverage` 显示本轮新覆盖了至少 4 个镜头家族
- [ ] 每个探索实验都在跑前写了 `--expect`
- [ ] 至少一次外部检索，新学到的工具已写进套路库
- [ ] 偏离预期的结果都已深挖并记成发现，发现里没有下一步
- [ ] 汇报只说发现了什么，不替研究员决定下一步
