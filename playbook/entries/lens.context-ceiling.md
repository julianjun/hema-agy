---
id: lens.context-ceiling
title: 多看几帧有用吗
kind: lens
tags: [视频, 规模与数据量]
applies_to: [video]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Is Space-Time Attention All You Need for Video Understanding?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/bertasius21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 规模与数据量
---

## 什么时候用
可变视频长度。

## 最小做法
等间距增加帧数，对照固定帧数扩大时间跨度。

## 看什么信号
只对跨度敏感支持长程线索。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
