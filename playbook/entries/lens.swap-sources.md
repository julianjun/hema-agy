---
id: lens.swap-sources
title: 迁移方向是否对称
kind: lens
tags: [域泛化, 分类, 分布偏移与迁移]
applies_to: [domain, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "WILDS: A Benchmark of in-the-Wild Distribution Shifts"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/koh21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 分布偏移与迁移
---

## 什么时候用
有两个可交换来源。

## 最小做法
对齐共有类别和训练组数，互换训练与评估来源，分别减各自同域误差。

## 看什么信号
只有单向下降时排查覆盖不足。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
