---
id: lens.novelty-ring
title: 新类别还是新外观
kind: lens
tags: [域泛化, 检索与度量, 分布偏移与迁移]
applies_to: [domain, retrieval]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Transfer-Based Semantic Anomaly Detection
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/deecke21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 分布偏移与迁移
---

## 什么时候用
外部样本可标已知与未知。

## 最小做法
交叉划分新旧类别和新旧环境，各格看异常分数。

## 看什么信号
已知新环境也被拒绝时异常分数混入域信息。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
