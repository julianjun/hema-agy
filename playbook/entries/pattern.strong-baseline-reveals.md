---
id: pattern.strong-baseline-reveals
title: 认真调好的老方法打败了新方法：问题出在评测而非结构
kind: pattern
tags: [motivation, baseline, evaluation, rigor]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: "nnU-Net: a self-configuring method for deep learning-based biomedical image segmentation"
  venue: Nature Methods
  year: 2021
- title: "nnU-Net Revisited: A Call for Rigorous Validation in 3D Medical Image Segmentation"
  venue: MICCAI
  year: 2024
- title: Bag of Tricks for Image Classification with Convolutional Neural Networks
  venue: CVPR
  year: 2019
status: seed
scope: seed
---

## 什么时候用
领域里方法层出不穷但提升不稳定；怀疑很多改进来自配置差异。

## 最小做法
1. 把最强的老 baseline 按同样预算认真调好。
2. 在统一协议下与新方法比较。
3. 拆解差距：多少来自配置、多少来自结构。

## 看什么信号
- 调好的 baseline 追平或超过新方法：可以写成评测问题的发现，并给出新的基准。

## 常见误读
- 这类发现本身就是一篇好文章的核心，不要只当作“准备工作”。

## 相关条目
fix.tune-the-baseline、lens.seed-variance
