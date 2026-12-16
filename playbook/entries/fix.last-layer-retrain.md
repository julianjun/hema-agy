---
id: fix.last-layer-retrain
title: 只重训最后一层：用平衡的小数据重训分类头
kind: fix
tags: [last layer retraining, spurious correlation, linear probe]
applies_to: [classification, representation]
cost: 分钟级
sources:
- title: Last Layer Re-Training is Sufficient for Robustness to Spurious Correlations
  venue: ICLR
  year: 2023
- title: "Just Train Twice: Improving Group Robustness without Training Group Information"
  venue: ICML
  year: 2021
status: seed
scope: seed
---

## 什么时候用
怀疑表征里其实有正确信息，只是分类头用错了。

## 最小做法
1. 冻结骨干，用来源/子群平衡的小数据重训线性头。
2. 比较最差子群指标。

## 看什么信号
- 重训头就能修好：问题在头不在表征，痛点不够深。
- 修不好：表征本身缺信息，痛点更深。

## 常见误读
- 平衡数据的选择要与测试集分开。

## 相关条目
lens.probe-with-control
