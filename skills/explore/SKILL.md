---
name: explore
description: Plan one researcher-controlled round of exploration on strong baselines. Use for "探索一下", "找找痛点", or a request for a new experimental round. Compare open questions, unfinished work and evidence for deeper investigation across the research line. Design independent experiments, wait for human selection and report findings within the approved scope.
---

# explore：无假设探索，从实验里撞出痛点

> 先广泛考虑可能的解释，挑出最能改变判断的比较。把观察与预期的差异留给研究员判断，不自动安排追查。原则见 docs/DESIGN_SOUL.md ①②③⑧。

## 开工前（静默）

```bash
rh status
rh constraint list
rh playbook coverage
```

读 `research/CONSTRAINTS.md`（算力、数据、选题范围是硬边界）、`research/HUMAN_FOCUS.md`（⭐ 优先，🗑 不碰）、
先用 `rh task tree T001 --overview` 看主线、未覆盖角度与未完项。把上轮结论遮住，独立想一遍最有价值的问题。第二步再看 `rh task tree T001`、`rh finding list` 和 `research/lit/DOUBTS.md`。按 research-copilot 的派活规则用 `rh data find 库名` 核对已有事实和适用单位。

## 一轮探索：六步

### 1. 先盲想（不看文献结论）
只看主线、任务定义与数据。从不同角度写值得区分的解释，先不铺开具体实验。确实未看文献结论时标 `origin: blind`，已读过就注明上下文影响并区分任务发散与论文启发，存到本轮草稿
`scratch/explore/round-N.md`。问自己：数据是怎么产生的？测量过程哪里会引入与标签无关的信号？
真实使用时和评测时有什么不同？两代 baseline 共享了哪些没人质疑的设定？

### 2. 再看地图，补盲区
读 `research/lit/` 的版图与 DOUBTS.md，再写一批（`origin: lit`）。然后**逐个镜头家族**过一遍种子库：

```bash
rh playbook lenses
rh playbook search "来源 表征 捷径" --kind lens --diverse
rh playbook show lens.site-signature
```

**库里没有不代表没有办法。** 至少做一次外部检索，专找**其他领域**分析同类问题的成熟工具（统计学、组学、
天文、遥感、语音、推荐系统、因果推断……）。有联网工具就自己查；没有就生成网页包交研究员转发：

```bash
rh web build --mode crossdomain --topic "用于量化表征中混杂来源信号的跨领域分析工具"
```

不确定的事实**去查，不要装作知道**。查到的新工具用 `rh playbook add` 记下（见“套路库增长”）。

### 3. 分三路起草，再合并
新一轮分三路各写一份草稿，互不看对方的稿。有子代理时各派一个，没有时依次写，写大胆一路前不看顺着结果那一路。
- **human**：研究员原话、笔记和批注里点名想看的。
- **gradient**：顺着往轮结果的“梯度”：哪个现象最值得追，追下去能排除什么。首轮没有这一路。
- **bold**：不靠往轮证据的大胆尝试：打破默认前提、借别的领域的工具、换完全不同的角度。

新一轮默认先请执笔方（Gemini 网页版、Claude 云端或 Agy，研究员挑）出方案，按 `research-copilot/references/relay.md` 打包、取回、审稿，再把采纳的条目归入相应一路，保留执笔方原话。合并时用下一步的标准取舍，在 `selection.lanes` 写清三路各提了什么、留下哪些。不要只盯着上一轮。

### 4. 去重、两两比较、挑多样的
合并同一镜头、同一对照的候选。两两比较（信息量、成本、是否触犯约束），打乱顺序再比，不要一次性打分。
考虑至少四个镜头家族，包括领域外工具和可疑前提。先比较尚未覆盖的角度、有价值的未完项和深入异常各能排除什么解释。列举角度不设实验数量指标。只有上轮证据足以改变判断、且比其他角度更值得时才深挖。子群线索最终用独立材料复验。
把不同解释预测相反的对照排到首轮，写明最能动摇默认做法的结果与反例。候选按原问题分支归并，预算内共用输入和计算，避免全选最容易跑的同类测量。保留有信息价值的强参照和超出本轮预算的问题。区分实现与领域问题需要两个 baseline 对照。只有一个时可以先找线索，不能据此推断领域共性。

### 5. 写预期，送审，再跑
跑前记录参照来源、预期范围和相反预测。没有数值依据时先写可证伪的排序或置换参照，不编造精确数字。发现只用获准的开发材料。主体分组缺失可在同一对象上做配对诊断，公开数据只有官方划分时照用并标明局限，标注残缺可看已标区域。已知同源样本不跨组。独立性无法核实时不报告独立泛化。候选较多时记录全部比较，用未参与发现的样本复验，避免把偶然的极值当成结论。示例如下。

```bash
rh exp new --task T002 --title "线性探针预测数据来源" --kind explore --purpose "检验冻结表征里是否含可读出的来源信号" --expect "来源预测准确率接近置换参照" --lens lens.site-signature --why-human "看模型是不是记住了数据来自哪里" --how-brief "冻结两个 baseline，用线性探针分别预测来源和类别" -- python scripts/probe_source.py
```

按 research-copilot 的派活流程填 selection、outline 和 glossary。每项用大白话写做什么、为什么、怎么做、什么算意外，英文术语都给解释，研究员只看方案卡就能判断。只设计这一轮，任何一项单独执行都能回答自己的问题。一项就够时不加量。用 `rh task plan` 送审，逐项确认后按原题名和轮次号登记。复盘后停止。深挖中需要新增实验时留到单独获批的下一轮。

### 6. 区分观察、波动和有判断价值的发现
在已批范围内核对偏差、样本和反例。先判断幅度是否超过合理波动，能否改变对原问题的判断。普通波动只留在本项复盘，证据不足写明未定。明确且有解释价值的意外可记为发现，注明是否复现。新增干预、复验或更换模型等留到人类要求设计新轮次时，与其他角度比较后再决定是否采用 [深入分析办法](references/deep_analysis.md)。

```bash
rh finding new --title "两个 baseline 的表征都能以 0.93 准确率读出数据来源，远超预期" --exp EXP-012 --observed "来源探针 0.93，类别探针 0.88" --surprise "预期接近随机" --lens lens.site-signature --replicated "两个 baseline 同向" --magnitude "跨来源宏 F1 掉 15 个点" --salience high
```

- 发现只写事实、偏差、复现情况和还不能排除的解释。**不写下一步、不写建议**（系统会拒绝）。
- 有价值但次要的发现可标 `--salience low`，看板会自动折叠。研究员删掉（🗑）的，不要换个说法重新提。
- 符合预期的结果在实验复盘里写一句即可，不记成发现。
- 某张图要人眼判断时请研究员看，先写清正常和反常各是什么样，你自己的看法等研究员答完再展开：

```bash
rh look new --exp EXP-012 --figure figures/attention.png --ask "高亮是否落在主体上" --normal "高亮集中在图像中间的主体" --unusual "高亮大片落在背景或四角" --meaning "读出可能在记背景" --ai-view "四角偏亮，拿不准"
```

## 套路库增长

学到新套路（尤其外部检索来的工具）：

```bash
rh playbook add --title "用 kBET 量化表征中的来源混杂" --kind tool --tags "批次效应,来源" --body-file scratch/explore/kbet.md --source "Büttner et al. Nature Methods 2019"
```

正文需含 `## 什么时候用`、`## 最小做法`、`## 看什么信号`。去掉领域名仍成立、能用于两类以上任务的，
确认有效后用 `rh playbook promote <id>` 升到本机通用库（自动做领域词检查）；否则留在本课题库。

## 不够深、不够巧的典型症状（自查）

- 只看总指标，没看原始样本和切片。
- 只考虑换模型或换超参，忽略可能推翻当前解释的不同角度。
- 解释只有一个，没有构造能区分两个解释的对照。
- 没有用过任何外领域的分析工具。
- 只在一个 baseline 上看到就下结论。

## 完成标准

- [ ] 本轮草稿里有盲想和文献两种来源的候选，并标了来源
- [ ] 三路各自起草，`selection.lanes` 交代了取舍，方案卡研究员能读懂
- [ ] 草稿从至少四个家族思考，`rh playbook coverage` 如实记录实际覆盖，未执行的角度不算成果
- [ ] 每个探索实验都在跑前写了 `--expect`
- [ ] 至少一次外部检索，新学到的工具已写进套路库
- [ ] 在已批范围内核对偏差与反例，证据不足时说明限制，发现里没有下一步
- [ ] 汇报只说发现了什么，不替研究员决定下一步
