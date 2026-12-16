---
id: lens.rater-split
title: 标注者差异能否解释子群
kind: lens
tags: [标签噪声, 分类, 标注协议与分歧]
applies_to: [noise, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Understanding Instance-Level Label Noise: Disparate Impacts and Treatments"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/liu21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
存在重复判读。

## 最小做法
固定样本分别对照各判读者与共识，比较子群错误差。

## 看什么信号
换参考即反转时先报告分歧。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
