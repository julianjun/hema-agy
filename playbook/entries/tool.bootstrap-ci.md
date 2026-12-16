---
id: tool.bootstrap-ci
title: 自助法置信区间与配对检验
kind: tool
tags: [bootstrap, confidence interval, paired test, statistics]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟级
sources:
- title: An Introduction to the Bootstrap
  venue: Chapman & Hall
  year: 1993
  note: Efron & Tibshirani 教材
status: seed
scope: seed
---

## 什么时候用
任何需要比较两个方法或两个子群的结论。

## 最小做法
1. 对测试样本（或按个体/来源分块）有放回抽样 1000 次，重算指标。
2. 报告 95% 区间；比较两方法时用配对抽样。

## 看什么信号
- 区间不重叠或配对差的区间不含 0：差异较可靠。

## 常见误读
- 样本不独立（同一个体多张图）时要按个体抽样。

## 相关条目
lens.seed-variance
