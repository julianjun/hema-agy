---
id: lens.clinical-cost-weighting
title: 按临床代价看错误：漏诊、误诊、延误各自代价不同
kind: lens
family: 评测口径
tags: [clinical cost, decision curve, utility]
applies_to: [classification, detection, segmentation]
cost: 分钟级
sources:
- title: "Metrics reloaded: recommendations for image analysis validation"
  venue: Nature Methods
  year: 2024
status: seed
scope: seed
---

## 什么时候用
痛点第②条：要说明错误在真实临床流程里的后果。

## 最小做法
1. 从临床指南或流程中写出每类错误的后果。
2. 把混淆矩阵映射为代价，比较 baseline。
3. 有条件时画决策曲线。

## 看什么信号
- 平均指标接近但高代价错误差别大：痛点的后果论证有力。

## 常见误读
- 代价设定要有领域依据，不能自己拍。

## 相关条目
lens.metric-sanity
