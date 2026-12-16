---
id: lens.neighborhood-audit
title: 邻居审计：嵌入空间里每个样本的近邻是谁
kind: lens
family: 表征几何
tags: [kNN, retrieval, embedding audit]
applies_to: [representation, classification, retrieval]
cost: 分钟级
sources:
- title: Out-of-Distribution Detection with Deep Nearest Neighbors
  venue: ICML
  year: 2022
  url: "https://proceedings.mlr.press/v162/sun22d.html"
  note: 借鉴深层邻距，来源比例为额外诊断。
status: seed
scope: seed
---

## 什么时候用
想直观看表征学到了什么；想解释某个错误样本为什么错。

## 最小做法
1. 对每个测试样本取训练集中的 k 个近邻。
2. 统计近邻与查询样本共享类别、来源、采集条件的比例。
3. 对错误样本，展示其近邻，看它被拉向了哪里。

## 看什么信号
- 近邻更常共享来源而非类别：与来源指纹相互印证。
- 错误样本的近邻都来自某个特定子群：定位错误来源。

## 常见误读
- 近邻比例受类别频率影响，要与随机基线比较。

## 相关条目
lens.site-signature
