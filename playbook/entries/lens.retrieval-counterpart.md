---
id: lens.retrieval-counterpart
title: 证据能区分前两名吗
kind: lens
tags: [检索与度量, 可解释性, 特征归因与反事实]
applies_to: [retrieval, explain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "RetrievalGuard: Provably Robust 1-Nearest Neighbor Image Retrieval"
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/wu22o.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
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
检索给出可视化理由。

## 最小做法
解释前两候选的相似度差，局部遮挡后看差值和排序。

## 看什么信号
两者同时下降但差值不变说明只有共享证据。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
