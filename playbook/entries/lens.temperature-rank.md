---
id: lens.temperature-rank
title: 校准是否偷偷改了决策
kind: lens
tags: [压缩, 分类, 推理与决策]
applies_to: [compression, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
使用单个正温度。

## 最小做法
核同一样本缩放前后的类别排序与负对数似然。

## 看什么信号
类别翻转提示流程中还有阈值或数值变化。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
