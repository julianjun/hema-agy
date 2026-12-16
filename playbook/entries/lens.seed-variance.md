---
id: lens.seed-variance
title: 随机性体检：差异是不是比随机种子带来的波动还小
kind: lens
family: 评测口径
tags: [variance, seeds, significance, benchmark]
applies_to: [classification, segmentation, detection, representation]
cost: 多次训练
sources:
- title: Accounting for Variance in Machine Learning Benchmarks
  venue: MLSys
  year: 2021
status: seed
scope: seed
---

## 什么时候用
两个方法差距不到 1–2 个点；论文只报告单次结果。

## 最小做法
1. 至少 3 个随机种子（数据划分、初始化、数据顺序分别变）。
2. 报告均值、标准差或 bootstrap 置信区间。
3. 与观测到的差异比较。

## 看什么信号
- 差异小于种子波动：发现不成立或需要更多证据。

## 常见误读
- 只换初始化种子会低估方差，数据划分也要换。

## 相关条目
pitfall.single-seed、tool.bootstrap-ci
