---
id: lens.selective-prediction
title: 拒识曲线：只让模型回答有把握的样本，风险能降多少
kind: lens
family: 校准与不确定性
tags: [selective prediction, risk-coverage, abstention, triage]
applies_to: [classification, segmentation]
cost: 分钟级
sources:
- title: Selective Classification for Deep Neural Networks
  venue: NeurIPS
  year: 2017
status: seed
scope: seed
---

## 什么时候用
真实流程允许“转人工复核”；想知道模型的不确定性是否能用来分流。

## 最小做法
1. 按置信度排序，画风险-覆盖率曲线。
2. 分来源、分类别画。
3. 比较多种不确定性估计（最大概率、熵、集成方差）。

## 看什么信号
- 低覆盖率时风险仍降不下来：模型对错误样本同样自信，分流不可用。

## 常见误读
- 要与真实流程的转人工比例对齐，不要只报曲线下面积。

## 相关条目
lens.calibration、fix.deep-ensembles
