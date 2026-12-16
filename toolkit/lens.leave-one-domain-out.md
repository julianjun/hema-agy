---
id: lens.leave-one-domain-out
title: 留一来源：每次拿出一个来源做测试
kind: lens
family: 分布偏移与迁移
tags: [domain generalization, leave-one-out, external validation]
applies_to: [classification, segmentation, detection, representation]
cost: 多次训练（或冻结特征下的多次线性探针）
sources:
- title: "WILDS: A Benchmark of in-the-Wild Distribution Shifts"
  venue: ICML
  year: 2021
- title: In Search of Lost Domain Generalization
  venue: ICLR
  year: 2021
status: seed
scope: seed
---

## 什么时候用
数据有多个来源；论文只报告混合划分的结果；想知道真实外部泛化能力。

## 最小做法
1. 每个来源轮流作为测试集，其余训练。
2. 报告每个来源的结果、平均与最差。
3. 与“混合随机划分”的结果并列。

## 看什么信号
- 留一来源远低于混合划分：论文报告的数字高估了实际表现。
- 某个来源总是最差：查它的采集条件。

## 常见误读
- 来源数量少时最差值波动大，给置信区间并说明样本量。

## 相关条目
lens.accuracy-on-the-line、lens.site-signature
