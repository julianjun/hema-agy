---
id: lens.data-scaling-curve
title: 数据量曲线：加数据能不能解决，还要加多少
kind: lens
family: 规模与数据量
tags: [learning curve, scaling, data efficiency]
applies_to: [classification, segmentation, detection, representation]
cost: 多次训练（或冻结特征下的多次探针）
sources:
- title: Deep Learning Scaling is Predictable, Empirically
  venue: arXiv
  year: 2017
  note: Baidu Research 技术报告
- title: Scaling Laws for Neural Language Models
  venue: arXiv
  year: 2020
  note: OpenAI 技术报告
status: seed
scope: seed
---

## 什么时候用
有人会问“这个问题是不是多标点数据就好了”。痛点第③条的必做对照之一。

## 最小做法
1. 训练集按 10%、25%、50%、100% 子采样（分来源、分类别保持比例）。
2. 画指标-数据量曲线（对数横轴），并单独画痛点子群的曲线。
3. 外推到 2×、4× 数据。

## 看什么信号
- 痛点子群的曲线几乎平：加数据不解决，痛点更站得住。
- 曲线仍在陡升：先说明“数据不足”是主要解释。

## 常见误读
- 子采样要固定随机种子并重复，小数据点方差大。

## 相关条目
protocol.naive-fix-battery
