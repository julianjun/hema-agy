---
id: tool.influence-tracing
title: 影响追踪：哪些训练样本导致了这个预测
kind: tool
tags: [influence functions, TracIn, data attribution]
applies_to: [classification, representation]
cost: 小时级
sources:
- title: Understanding Black-box Predictions via Influence Functions
  venue: ICML
  year: 2017
  note: best paper
- title: Estimating Training Data Influence by Tracing Gradient Descent
  venue: NeurIPS
  year: 2020
status: seed
scope: seed
---

## 什么时候用
想知道某类错误是被哪些训练样本“教”出来的。

## 最小做法
1. 对错误样本计算训练样本的影响分数（TracIn 更易实现）。
2. 看高影响样本是否集中在某个来源、标注者或子群。

## 看什么信号
- 错误被少数来源或错标样本驱动：痛点指向数据而非模型。

## 常见误读
- 深网络上的影响估计近似误差大，只作线索，需删除验证。

## 相关条目
lens.label-noise-audit
