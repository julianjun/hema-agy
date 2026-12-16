---
id: lens.retrieval-abstain
title: 检索能拒绝无匹配查询吗
kind: lens
tags: [检索与度量, 校准与不确定性]
applies_to: [retrieval]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Out-of-Distribution Detection with Deep Nearest Neighbors
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/sun22d.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 校准与不确定性
---

## 什么时候用
部分查询无真值候选。

## 最小做法
固定图库，分别删除全部正例与相同数量负例，比较最近距离。

## 看什么信号
无正例仍低距时距离难以支持拒答。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
