---
id: fix.temperature-scaling
title: 温度缩放：一个参数修校准
kind: fix
tags: [calibration, temperature scaling, post-hoc]
applies_to: [classification, segmentation]
cost: 分钟级
sources:
- title: On Calibration of Modern Neural Networks
  venue: ICML
  year: 2017
status: seed
scope: seed
---

## 什么时候用
任何校准相关痛点。

## 最小做法
1. 在验证集上拟合一个温度。
2. 分别在分布内和分布外测试集上报告校准指标。

## 看什么信号
- 分布内修好、分布外仍差：痛点在偏移下的不确定性，而非一般校准。

## 常见误读
- 在测试集上拟合温度是泄漏。

## 相关条目
lens.calibration
