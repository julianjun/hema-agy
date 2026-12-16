---
id: lens.task-id-oracle
title: 模型是否偷看了任务编号
kind: lens
tags: [持续学习, 评测口径]
applies_to: [continual]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Kernel Continual Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/derakhshani21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 评测口径
---

## 什么时候用
旧新类别共存。

## 最小做法
分别限制与不限制可选任务头，保持样本相同。

## 看什么信号
给任务编号才好时不能外推到无提示流。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
