---
id: fix.normalized-gallery
title: 统一图库和查询归一化
kind: fix
tags: [检索与度量, 简单对照]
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
向量长度差异大。

## 最小做法
双端同时单位化，保持候选库不变，与原始内积比较。

## 看什么信号
原范数含质量信息时可能误提劣图。
