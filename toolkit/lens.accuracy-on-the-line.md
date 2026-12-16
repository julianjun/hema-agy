---
id: lens.accuracy-on-the-line
title: 在线上还是线外：分布内与分布外精度的线性关系
kind: lens
family: 分布偏移与迁移
tags: [OOD, effective robustness, agreement on the line]
applies_to: [classification, representation]
cost: 分钟级（需要多个模型）
sources:
- title: "Accuracy on the Line: on the Strong Correlation Between Out-of-Distribution and In-Distribution Generalization"
  venue: ICML
  year: 2021
- title: "Agreement-on-the-Line: Predicting the Performance of Neural Networks under Distribution Shift"
  venue: NeurIPS
  year: 2022
status: seed
scope: seed
---

## 什么时候用
有多个模型（不同骨干、不同预训练、不同代 baseline）；想判断某个模型的外部表现是“随分布内一起涨”还是有额外的鲁棒性。

## 最小做法
1. 对一组模型，在分布内和分布外测试集上各算精度（建议 probit 尺度）。
2. 拟合一条线，看目标模型在线上还是线上方。
3. 找“离线”的来源或模型。

## 看什么信号
- 某种偏移下所有模型都在线外、相关性弱：这种偏移不随模型变强而自动解决，是好痛点。
- 新方法明显在线上方：有效鲁棒性，而不只是分布内变强。

## 常见误读
- 少数模型拟合的线不可靠；不同偏移类型要分开拟合。

## 相关条目
lens.leave-one-domain-out
