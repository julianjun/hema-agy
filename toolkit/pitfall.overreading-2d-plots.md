---
id: pitfall.overreading-2d-plots
title: 从二维降维图读出簇和距离
kind: pitfall
tags: [t-SNE, UMAP, visualization]
applies_to: [representation]
cost: "—"
sources:
- title: How to Use t-SNE Effectively
  venue: Distill
  year: 2016
status: seed
scope: seed
---

## 什么时候用
论文或汇报中出现 t-SNE / UMAP 图的时候。

## 最小做法
1. 只用二维图提出问题。
2. 用原空间的定量指标回答问题。

## 看什么信号
- 原空间指标与二维图印象一致：才可写进结论。

## 常见误读
- 参数稍改，图就完全不同。

## 相关条目
tool.embedding-viz-with-care
