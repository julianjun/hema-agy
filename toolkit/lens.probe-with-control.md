---
id: lens.probe-with-control
title: 带对照的探针：表征里“有”某信息，还是探针自己学会了
kind: lens
family: 表征几何
tags: [linear probe, control task, selectivity]
applies_to: [representation]
cost: 分钟级
sources:
- title: Designing and Interpreting Probes with Control Tasks
  venue: EMNLP
  year: 2019
status: seed
scope: seed
---

## 什么时候用
想用线性探针证明表征编码了某种性质（类别、来源、属性）。

## 最小做法
1. 用线性探针预测目标性质。
2. 构造对照任务：随机打乱标签但保持标签分布，或用随机初始化的网络特征。
3. 报告选择性 = 真实任务准确率 - 对照任务准确率。

## 看什么信号
- 选择性高才说明表征确实编码了该性质。

## 常见误读
- 探针越强，越容易“自己学会”。优先用线性探针，报告正则强度。

## 相关条目
lens.site-signature
