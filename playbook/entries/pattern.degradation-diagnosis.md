---
id: pattern.degradation-diagnosis
title: 反常退化：本该更好的设置反而更差，且不是过拟合
kind: pattern
tags: [motivation, degradation, optimization]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Deep Residual Learning for Image Recognition
  venue: CVPR
  year: 2016
  note: best paper
status: seed
scope: seed
---

## 什么时候用
加大模型、加深网络、加更多数据或更长训练后，训练集指标也变差。

## 最小做法
1. 同时看训练和测试曲线，排除过拟合解释。
2. 构造“理论上至少不会更差”的对照（如更深模型可以学成恒等映射）。
3. 若对照仍更差，问题在优化或结构，而不在容量。

## 看什么信号
- “理论上不应更差”的对照在实验里更差：一个清晰、难以反驳的 motivation。

## 常见误读
- 先排除实现错误和超参数没调好，否则结论站不住。

## 相关条目
protocol.minimal-pair
