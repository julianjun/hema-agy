---
id: fix.domain-alignment
title: 特征对齐与梯度反转
kind: fix
tags: [domain adaptation, adversarial, feature alignment]
applies_to: [classification, segmentation, detection, representation]
cost: 一次训练
sources:
- title: Domain-Adversarial Training of Neural Networks
  venue: JMLR
  year: 2016
  url: "https://jmlr.org/papers/v17/15-239.html"
  note: 使用未标注目标数据时应明确属于适应设定，不称为目标不可见。
status: seed
scope: seed
---

## 什么时候用
痛点是来源差异，且训练时能拿到多个来源的数据。

## 最小做法
1. 加来源判别器 + 梯度反转。与等预算、不回传来源梯度的对照比较。
2. 看来源可预测性是否下降、任务指标是否保持。

## 看什么信号
- 来源信号去掉了但任务指标也掉：说明来源与类别纠缠，简单对齐会误伤，痛点更深。

## 常见误读
- 对齐类方法对超参敏感，至少调学习率与权重。

## 相关条目
lens.batch-effect-metrics
