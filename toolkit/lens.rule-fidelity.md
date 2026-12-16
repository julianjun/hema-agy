---
id: lens.rule-fidelity
title: 易懂的规则付出了什么代价
kind: lens
tags: [可解释性, 特征归因与反事实]
applies_to: [explain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: On the price of explainability for some clustering problems
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/laber21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
用规则解释聚类结果。

## 最小做法
固定簇中心，限制规则树深度，画留出失真与叶子数曲线。

## 看什么信号
规则稳定但偏离原簇时不能当忠实解释。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
