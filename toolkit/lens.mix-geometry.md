---
id: lens.mix-geometry
title: 混合图像是否对应混合语义
kind: lens
tags: [自监督与基础模型, 生成, 增强副作用]
applies_to: [representation, generation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Augmentation as Feature Manipulation
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/shen22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
训练采用线性混合。

## 最小做法
对类内外配对按比例混合，测表示偏离端点连线的距离。

## 看什么信号
图像占比与目标面积不一致时分开报告。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
