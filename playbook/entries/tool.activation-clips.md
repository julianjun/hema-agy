---
id: tool.activation-clips
title: 逐通道饱和图
kind: tool
tags: [压缩, 分析工具]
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
低精度模型个别输入崩溃。

## 最小做法
记录上下限截断比例及绝对误差，按通道与来源交叉。

## 看什么信号
高饱和无输出影响时先查残差旁路。
