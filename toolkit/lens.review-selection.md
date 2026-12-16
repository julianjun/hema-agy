---
id: lens.review-selection
title: 复核样本偏向明显错误吗
kind: lens
tags: [标签噪声, 标注协议与分歧]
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
family: 标注协议与分歧
---

## 什么时候用
人工预算只能抽一部分。

## 最小做法
同等预算做均匀随机和高损失抽样，分别记录错标率与覆盖。

## 看什么信号
高损失组的错标率不可外推全体。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
