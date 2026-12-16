---
id: lens.matched-domain
title: 相同内容换来源
kind: lens
tags: [域泛化, 自监督与基础模型, 分布偏移与迁移]
applies_to: [domain, representation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Domain Generalization using Causal Matching
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/mahajan21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 分布偏移与迁移
---

## 什么时候用
有配对对象和来源元数据。

## 最小做法
对象内比较跨设备距离，对照内容不同但设备相同的距离。

## 看什么信号
前者更大提示采集敏感，配准错误也能造成同象。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
