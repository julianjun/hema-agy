---
id: tool.batch-effect-metrics
title: 批次效应指标工具箱（来自单细胞组学）
kind: tool
tags: [kBET, LISI, silhouette, scIB, cross-domain]
applies_to: [representation]
cost: 分钟级
sources:
- title: Benchmarking atlas-level data integration in single-cell genomics
  venue: Nature Methods
  year: 2022
status: seed
scope: seed
---

## 什么时候用
需要量化“来源混合程度”和“类别保持程度”两个相反目标。

## 最小做法
1. 用公开实现计算 iLISI / cLISI、kBET、ASW（按来源与按类别）。
2. 报告两类指标的权衡图。

## 看什么信号
- 方法在两轴上的位置清楚，便于说明“去混杂”是否误伤语义。

## 常见误读
- 指标默认来源间类别组成相似，组成不平衡时要分层。

## 相关条目
lens.batch-effect-metrics
