---
id: fix.reweight-resample
title: 重加权与重采样：类别平衡、logit 调整
kind: fix
tags: [class imbalance, reweighting, logit adjustment, long-tail]
applies_to: [classification, detection, segmentation]
cost: 每种一次训练
sources:
- title: Class-Balanced Loss Based on Effective Number of Samples
  venue: CVPR
  year: 2019
- title: Long-tail learning via logit adjustment
  venue: ICLR
  year: 2021
status: seed
scope: seed
---

## 什么时候用
痛点集中在少数类或少数子群。

## 最小做法
1. 试按类频率重采样、类平衡损失、事后 logit 调整（无需重训）。
2. 若有子群标签，试按子群重加权。

## 看什么信号
- 少数群体指标提升有限或以多数群体大幅下降为代价：简单平衡不够。

## 常见误读
- logit 调整是零成本对照，一定先试。

## 相关条目
fix.last-layer-retrain、lens.spurious-group
