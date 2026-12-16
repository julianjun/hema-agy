---
id: fix.domain-alignment
title: 特征对齐：对抗式域对齐、统计量对齐
kind: fix
tags: [domain adaptation, adversarial, feature alignment]
applies_to: [classification, segmentation, detection, representation]
cost: 一次训练
sources:
- title: Domain-Adversarial Training of Neural Networks
  venue: JMLR
  year: 2016
- title: "Deep CORAL: Correlation Alignment for Deep Domain Adaptation"
  venue: ECCV
  year: 2016
  note: ECCV Workshops，需核
status: needs_check
scope: seed
---

## 什么时候用
痛点是来源差异，且训练时能拿到多个来源的数据。

## 最小做法
1. 加来源判别器 + 梯度反转，或对齐各来源特征均值与协方差。
2. 看来源可预测性是否下降、任务指标是否保持。

## 看什么信号
- 来源信号去掉了但任务指标也掉：说明来源与类别纠缠，简单对齐会误伤，痛点更深。

## 常见误读
- 对齐类方法对超参敏感，至少调学习率与权重。

## 相关条目
lens.batch-effect-metrics
