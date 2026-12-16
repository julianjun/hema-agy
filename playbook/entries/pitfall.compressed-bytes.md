---
id: pitfall.compressed-bytes
title: 参数位宽没有计入额外存储
kind: pitfall
tags: [压缩, 常见误判]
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
模型含码表或量化尺度。

## 最小做法
量磁盘体积、加载常驻和推理峰值，分别含元数据。

## 看什么信号
文件缩小但峰值上升时不能宣称省显存。
