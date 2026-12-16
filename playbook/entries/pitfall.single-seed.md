---
id: pitfall.single-seed
title: 单次运行下结论
kind: pitfall
tags: [variance, seeds, reproducibility]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Accounting for Variance in Machine Learning Benchmarks
  venue: MLSys
  year: 2021
status: seed
scope: seed
---

## 什么时候用
差异小、样本少、训练不稳定时。

## 最小做法
1. 至少 3 个种子。
2. 报告区间。

## 看什么信号
- 差异在种子波动以内：不写成发现。

## 常见误读
- 只挑最好的一次报告是误导。

## 相关条目
lens.seed-variance
