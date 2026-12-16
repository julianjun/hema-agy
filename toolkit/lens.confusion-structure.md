---
id: lens.confusion-structure
title: 混淆结构：错误集中在哪些类别对，是否沿某种层级或连续谱
kind: lens
family: 错误结构
tags: [confusion matrix, hierarchy, fine-grained]
applies_to: [classification, detection]
cost: 分钟级
sources:
- title: "Making Better Mistakes: Leveraging Class Hierarchies with Deep Networks"
  venue: CVPR
  year: 2020
status: seed
scope: seed
---

## 什么时候用
细粒度类别；类别之间存在发育、程度或层级关系；少数类别对占了大部分错误。

## 最小做法
1. 画归一化混淆矩阵，按类别语义排序。
2. 列出贡献最多错误的前 5 个类别对。
3. 判断这些错误是“相邻级别”的合理错误还是“远距离”的严重错误。

## 看什么信号
- 错误集中在语义相邻的类别：可能是标签本身连续，评测该用有序或层级指标。
- 出现远距离错误：更严重，值得单独分析。

## 常见误读
- 混淆矩阵受类别频率影响，要看归一化版本并报告样本数。

## 相关条目
lens.label-noise-audit、lens.metric-sanity
