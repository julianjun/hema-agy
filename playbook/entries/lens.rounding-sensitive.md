---
id: lens.rounding-sensitive
title: 均方舍入误差能预测任务损失吗
kind: lens
tags: [压缩, 优化与损失曲面]
applies_to: [compression]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "HAWQ-V3: Dyadic Neural Network Quantization"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/yao21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 优化与损失曲面
---

## 什么时候用
候选低精度层很多。

## 最小做法
逐层模拟舍入，比较重建误差排序和验证损失增量排序。

## 看什么信号
低误差高损失层对单一误差准则构成反例。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
