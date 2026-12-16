---
id: lens.rare-critical-cells
title: 罕见但关键的细胞：错一个的代价远大于平均
kind: lens
family: 校准与不确定性
tags: [rare class, clinical cost, blasts, triage]
applies_to: [classification]
cost: 分钟级
sources:
- title: Selective Classification for Deep Neural Networks
  venue: NeurIPS
  year: 2017
status: seed
scope: seed
---

## 什么时候用
少数类别（如原始细胞、异常形态）临床上决定是否复检或诊断，但在数据里很少。

## 最小做法
1. 与领域资料确认哪些类别的漏检后果最严重。
2. 单独报告这些类别的召回、置信度与拒识曲线。
3. 对比两个 baseline。

## 看什么信号
- 关键类别召回低且模型对其错误很自信：后果严重的痛点候选（第②条）。

## 常见误读
- 样本少时区间很宽，要用 bootstrap。

## 相关条目
lens.selective-prediction、lens.spurious-group
