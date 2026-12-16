---
id: lens.hub-load
title: 少数样本垄断近邻
kind: lens
tags: [检索与度量, 自监督与基础模型, 表征几何]
applies_to: [retrieval, representation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "RetrievalGuard: Provably Robust 1-Nearest Neighbor Image Retrieval"
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/wu22o.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 表征几何
---

## 什么时候用
检索经常返回相同对象。

## 最小做法
去同源后统计每个图库样本的入度，按类频率构造重排对照。

## 看什么信号
高入度伴随跨类误检才有下游代价。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
