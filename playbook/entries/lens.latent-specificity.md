---
id: lens.latent-specificity
title: 不同特征维度共享同一热图吗
kind: lens
tags: [可解释性, 自监督与基础模型, 特征归因与反事实]
applies_to: [explain, representation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Label-Free Explainability for Unsupervised Models
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/crabbe22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
解释无监督向量。

## 最小做法
在固定输入上分别解释两个低相关分量，以随机投影对照。

## 看什么信号
热图都相似时检查是否只反映边缘。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
