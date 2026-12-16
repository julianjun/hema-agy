---
id: fix.deep-ensembles
title: 深度集成：多个随机种子模型平均
kind: fix
tags: [ensembles, uncertainty, robustness]
applies_to: [classification, segmentation, detection, representation]
cost: 多次训练
sources:
- title: Simple and Scalable Predictive Uncertainty Estimation using Deep Ensembles
  venue: NeurIPS
  year: 2017
status: seed
scope: seed
---

## 什么时候用
不确定性、鲁棒性、稳定性相关痛点。集成是审稿人常问的强对照。

## 最小做法
1. 训练 3–5 个不同种子的模型并平均。
2. 看痛点指标是否明显改善。

## 看什么信号
- 集成大幅改善：问题可能是方差而非偏差。

## 常见误读
- 集成成本高，若约束不允许部署多模型，要在痛点里说明。

## 相关条目
lens.selective-prediction
