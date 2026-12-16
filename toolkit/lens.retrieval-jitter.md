---
id: lens.retrieval-jitter
title: 近邻名次对微小移动敏感吗
kind: lens
tags: [检索与度量, 不变性与扰动]
applies_to: [retrieval]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "RetrievalGuard: Provably Robust 1-Nearest Neighbor Image Retrieval"
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/wu22o.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 不变性与扰动
---

## 什么时候用
第一和第二名很接近。

## 最小做法
对查询做保持语义的轻微平移，分间距统计首名翻转率与正确率。

## 看什么信号
名次翻转但同类命中稳定时影响有限。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
