---
id: lens.detection-waterfall
title: 漏检发生在哪一步
kind: lens
tags: [检测, 错误结构]
applies_to: [detection]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: What Makes for End-to-End Object Detection?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/sun21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 错误结构
---

## 什么时候用
能导出候选与终框。

## 最小做法
按固定匹配规则依次计候选覆盖、分类通过、抑制后保留。

## 看什么信号
候选已漏时不能归咎抑制。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
