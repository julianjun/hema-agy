---
id: pitfall.self-hit
title: 查询本身在图库
kind: pitfall
tags: [检索与度量, 常见误判]
applies_to: [retrieval]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "RetrievalGuard: Provably Robust 1-Nearest Neighbor Image Retrieval"
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/wu22o.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
数据来自同一集合。

## 最小做法
按内容和实例标识剔除自身，再单列同组其他视图。

## 看什么信号
排序骤降提示评价含自匹配。
