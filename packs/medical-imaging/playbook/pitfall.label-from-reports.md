---
id: pitfall.label-from-reports
title: 标签来自报告自动提取：标签噪声与选择偏差
kind: pitfall
tags: [report labels, NLP labeling, noise]
applies_to: [classification]
cost: "—"
sources:
- title: Hidden Stratification Causes Clinically Meaningful Failures in Machine Learning for Medical Imaging
  venue: ACM CHIL
  year: 2020
status: seed
scope: seed
---

## 什么时候用
数据集标签由文本报告自动抽取。

## 最小做法
1. 抽样人工复核标签。
2. 按子群统计标签错误率。

## 看什么信号
- 标签错误集中在某些子群：指标不可信。

## 常见误读
- 报告措辞因医院而异，会引入来源偏差。

## 相关条目
lens.label-noise-audit
