---
id: lens.label-noise-audit
title: 标签体检：错标、歧义样本有多少，集中在哪些类
kind: lens
family: 数据与标签
tags: [label noise, annotation, confident learning]
applies_to: [classification, segmentation, detection, representation]
cost: 小时级（需要交叉验证的预测概率）
sources:
- title: "Confident Learning: Estimating Uncertainty in Dataset Labels"
  venue: JAIR
  year: 2021
- title: Pervasive Label Errors in Test Sets Destabilize Machine Learning Benchmarks
  venue: NeurIPS
  year: 2021
  note: Datasets and Benchmarks track
status: seed
scope: seed
---

## 什么时候用
怀疑上限被标注质量卡住；类别边界本身模糊；不同标注者或不同来源的数据混在一起。

## 最小做法
1. K 折交叉验证得到每个样本的样本外预测概率。
2. 用置信学习估计“给定标签 vs 真实标签”的联合分布，列出最可疑的样本。
3. 人工抽看前 50 个，统计真错标、合理歧义、模型错三类的比例。
4. 按类别、来源、标注者分组统计可疑率。

## 看什么信号
- 可疑样本集中在少数类别对或少数来源：标注协议或数据来源问题，而非模型问题。
- 去掉可疑样本后测试集排名改变：评测结论本身不稳。

## 常见误读
- 可疑 ≠ 错标。罕见但正确的样本也会被标出，必须人工抽检。
- 用同一个模型既找错标又评估自己，会自我强化。

## 相关条目
lens.data-cartography、pitfall.test-set-tuning
