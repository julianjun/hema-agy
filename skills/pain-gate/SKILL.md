---
name: pain-gate
description: Test a promoted finding against the four pain-point criteria before any method design. Use when the researcher promotes a finding to a pain (PAIN-xxx), asks "这个是不是真痛点 / 值得做吗 / 够不够发顶会", or before method-design. Collects controlled-experiment evidence, real-world harm from authoritative domain sources, runs the naive-fix battery, and maps prior work; the researcher alone gives the verdict.
---

# pain-gate：四条标准，逐条取证

> 痛点必须**同时**满足四条（docs/DESIGN_SOUL.md ⑥）。你负责补证据，研究员负责裁决。
> “AI 觉得重要”不是证据；“先想个方法再说它能解决问题”更不是。

```bash
rh pain list
rh pain check PAIN-001
rh gate pain PAIN-001
```

## ① 实验验证过
- 有对照实验，最好在**两个 baseline**（跨代）或两个数据集上同向复现。
- 排除实现错误、种子波动、泄漏（explore 技能深挖步骤的第 1 步“先怀疑自己”）。

```bash
rh pain verify PAIN-001 EXP-012 EXP-015
rh pain replicated PAIN-001 "两个 baseline 在三个外部数据集上同向"
```

## ② 后果够大：在真实场景下真会出问题
- 写清在**什么真实使用场景**下、**坏到什么程度**（用研究员能懂的单位）。
- 后果要有权威依据：领域顶刊、权威指南与标准、监管报告、大型多中心研究（课题装了领域包时，
  出处清单见 `research/packs/` 和网页包里的“本课题领域出处”）。这些资料**只用来证明痛点，不借方法**。

```bash
rh pain scenario PAIN-001 "换一家机构的数据直接部署，不做任何再训练"
rh pain magnitude PAIN-001 "关键类别召回从 0.82 掉到 0.55"
rh pain harm PAIN-001 --ref "某权威指南" --says "要求该类样本必须人工复核，漏检会延误处理"
```

## ③ 简单修复不够（必须真跑）
- 列出领域内常见修复**和**外领域常见修复：`rh playbook list --kind fix`，按 protocol.naive-fix-battery 执行。
- 一定包括“把 baseline 调好”和“加数据”（数据量曲线）。修复要调过参数，只跑默认设置不算试过。

```bash
rh pain fix PAIN-001 --fix "强颜色增强" --exp EXP-020 --result "跨来源只恢复 2 个点，域内掉 1 个点" --source "领域惯例"
rh pain fix PAIN-001 --fix "测试时重估归一化统计量" --exp EXP-021 --result "恢复 4 个点，仍差 11 个点" --source "外领域常见做法"
```

- 简单修复**完美解决**：如实记录，研究员可判为“工程可解”。痛点大、简单方法完美解决，也可能是好文章，不要藏。

## ④ 领域内没解决好
- 找已有方法：没考虑到这个问题的，或考虑了但没解决好的。每条要有出处，并说清它为什么没解决好。
- 用文献库与查重：

```bash
rh lit takeaways --focus algo_idea
rh web build --mode novelty --topic "跨来源部署时表征中的来源信号导致关键类别漏检"
rh pain prior PAIN-001 --ref "CARD:some-method" --gap "只在混合划分上评测，没有测留一来源"
```

## 抽象到数学层面（为方法设计做准备）
用去掉领域词的语言写出痛点的数学结构：变量、目标、约束、什么关系被破坏了。
例如“表征 z 中与标签无关的来源变量 s 的可预测性过高，且 s 与标签在训练集上相关”。

```bash
rh pain abstraction PAIN-001 "表征中与标签无关的来源变量可预测性过高，且训练集中来源与标签相关"
```

## 交给研究员
`rh pain check` 四条都 ✅ 后，用人话向研究员汇报：每条一句话证据 + 最大的不确定性。
研究员在看板上裁决：立得住 / 还需补证据 / 工程可解 / 不重要。**你不能代判，也不能改 verdict 字段**。

## 完成标准
- [ ] `rh pain check` 四条都有证据，且第③条至少两种修复真跑过
- [ ] 第②条有权威出处，且只用于证明后果
- [ ] 数学抽象已写
- [ ] 汇报里没有替研究员下结论
