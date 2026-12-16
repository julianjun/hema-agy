---
id: lens.early-noise-fit
title: 疑似噪声何时被记住
kind: lens
tags: [标签噪声, 训练动态]
applies_to: [noise]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Understanding Instance-Level Label Noise: Disparate Impacts and Treatments"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/liu21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 训练动态
---

## 什么时候用
有逐样本训练曲线。

## 最小做法
在独立复核的错标与难例上比首次稳定拟合轮次。

## 看什么信号
二组重叠时不以晚学为删样标准。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
