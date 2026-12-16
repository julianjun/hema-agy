---
id: lens.group-calibration
title: 谁最容易被高估
kind: lens
tags: [域泛化, 长尾, 校准与不确定性]
applies_to: [domain, longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
- title: "WILDS: A Benchmark of in-the-Wild Distribution Shifts"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/koh21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 校准与不确定性
---

## 什么时候用
不同群体平均置信度不同。

## 最小做法
用固定校准分箱画各组命中率，按组重采样误差条。

## 看什么信号
小组区间重叠时不能仅凭柱高排序。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
