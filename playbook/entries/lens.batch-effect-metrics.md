---
id: lens.batch-effect-metrics
title: 批次效应量化：借单细胞组学的指标衡量来源混杂
kind: lens
family: 分布偏移与迁移
tags: [batch effect, kBET, LISI, integration, cross-domain tool]
applies_to: [representation]
cost: 分钟级
sources:
- title: A test metric for assessing single-cell RNA-seq batch correction
  venue: Nature Methods
  year: 2019
  note: kBET
- title: Fast, sensitive and accurate integration of single-cell data with Harmony
  venue: Nature Methods
  year: 2019
  note: LISI
- title: Benchmarking atlas-level data integration in single-cell genomics
  venue: Nature Methods
  year: 2022
  note: scIB 指标体系
status: seed
scope: seed
---

## 什么时候用
需要同时衡量“来源混得够不够开”和“类别分得够不够开”；单看线性探针准确率不够细。

## 最小做法
1. 在嵌入上计算来源的局部混合度（iLISI、kBET 拒绝率）与类别的局部纯度（cLISI、silhouette）。
2. 对多个 baseline 和多个处理方法（归一化、对齐）画“来源混合 vs 类别保持”的二维图。

## 看什么信号
- 能把“去掉来源信号”与“保住生物/语义信号”的权衡画出来：比单一指标更能说明痛点与方法取舍。

## 常见误读
- 组学指标默认假设各来源类别组成相近；组成差异大时要分层计算。

## 相关条目
lens.site-signature、tool.batch-effect-metrics
