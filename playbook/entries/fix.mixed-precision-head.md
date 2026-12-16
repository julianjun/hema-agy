---
id: fix.mixed-precision-head
title: 仅恢复输出层精度
kind: fix
tags: [压缩, 简单对照]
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
部署模型有极端分数。

## 最小做法
保留其余低比特权重，将最后一层切回高精度。

## 看什么信号
无效便排除输出量化主因。
