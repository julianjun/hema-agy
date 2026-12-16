---
id: pattern.quantization-budget
title: 从模型缩小追到转换开销
kind: pattern
tags: [压缩, 追溯影响]
applies_to: [compression]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "HAWQ-V3: Dyadic Neural Network Quantization"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/yao21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
位宽下降未加速。

## 最小做法
列出张量跨精度边界的次数和数据量，配纯整数兼容段。

## 看什么信号
开销来自数据加载时不归因于位宽。
