---
id: lens.detection-overlap
title: 定位误差是否被宽松匹配掩盖
kind: lens
tags: [检测, 评测口径]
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
family: 评测口径
---

## 什么时候用
能取连续重叠率。

## 最小做法
保持置信排序不变，在多个重叠门槛逐个匹配。

## 看什么信号
仅严格门槛下变化指向定位。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
