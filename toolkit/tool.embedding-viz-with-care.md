---
id: tool.embedding-viz-with-care
title: 降维可视化：t-SNE / UMAP 只看邻域，不看距离与簇大小
kind: tool
tags: [t-SNE, UMAP, visualization]
applies_to: [representation]
cost: 分钟级
sources:
- title: Visualizing Data using t-SNE
  venue: JMLR
  year: 2008
  url: "https://jmlr.org/papers/v9/vandermaaten08a.html"
  note: 以原空间验证解释。
status: seed
scope: seed
---

## 什么时候用
想直观看表征结构时。

## 最小做法
1. 至少两种困惑度或邻居数。
2. 用颜色同时标类别和来源。
3. 任何结论都要用 kNN 或批次效应指标在原空间复核。

## 看什么信号
- 只用来提出假设，不用来证明结论。

## 常见误读
- 簇间距离、簇大小在图里没有意义。

## 相关条目
pitfall.overreading-2d-plots
