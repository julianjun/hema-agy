---
id: pitfall.mean-hides-slices
title: 平均值掩盖切片：总体变好但关键子群变差
kind: pitfall
tags: [aggregation, Simpson's paradox, subgroups]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Hidden Stratification Causes Clinically Meaningful Failures in Machine Learning for Medical Imaging
  venue: ACM CHIL
  year: 2020
status: seed
scope: seed
---

## 什么时候用
任何汇报总体指标的时候。

## 最小做法
1. 同时报告按来源、类别、关键属性的切片指标。
2. 关注最差切片的变化。

## 看什么信号
- 总体与切片的变化方向相反：辛普森悖论或子群权衡。

## 常见误读
- 切片太多时会出现偶然的极端值，需多重比较校正或留出验证。

## 相关条目
lens.spurious-group、lens.slice-discovery
