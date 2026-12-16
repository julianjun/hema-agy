---
id: fix.test-time-adaptation
title: 测试时适配：重估归一化统计量、熵最小化
kind: fix
tags: [test-time adaptation, batch norm, TENT]
applies_to: [classification, segmentation]
cost: 分钟级
sources:
- title: "Tent: Fully Test-Time Adaptation by Entropy Minimization"
  venue: ICLR
  year: 2021
- title: Improving robustness against common corruptions by covariate shift adaptation
  venue: NeurIPS
  year: 2020
status: seed
scope: seed
---

## 什么时候用
跨来源、跨设备部署时性能下降，且可以拿到一批目标来源的无标签数据。

## 最小做法
1. 先试最简单的：用目标来源数据重估归一化层统计量。
2. 再试熵最小化类方法。
3. 注意报告所需的目标数据量与是否需要批量。

## 看什么信号
- 测试时适配就能消除大部分差距：痛点的“新颖性”要打折。

## 常见误读
- 有些部署场景一次只有一张图，测试时适配不可用；要结合约束判断。

## 相关条目
lens.leave-one-domain-out
