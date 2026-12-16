---
id: fix.tune-the-baseline
title: 把 baseline 调好：学习率、训练长度、分辨率、预训练权重
kind: fix
tags: [baseline tuning, fair comparison]
applies_to: [classification, segmentation, detection, representation]
cost: 多次训练
sources:
- title: Bag of Tricks for Image Classification with Convolutional Neural Networks
  venue: CVPR
  year: 2019
- title: "nnU-Net Revisited: A Call for Rigorous Validation in 3D Medical Image Segmentation"
  venue: MICCAI
  year: 2024
status: seed
scope: seed
---

## 什么时候用
任何痛点。第一个要排除的解释是“baseline 没调好”。

## 最小做法
1. 在同等预算下对 baseline 做小范围搜索（学习率、训练长度、输入分辨率）。
2. 用调好后的 baseline 重新确认痛点。

## 看什么信号
- 调好后痛点消失：不是痛点，是配置问题。

## 常见误读
- 不得为了衬托自己而压低 baseline。

## 相关条目
pattern.strong-baseline-reveals
