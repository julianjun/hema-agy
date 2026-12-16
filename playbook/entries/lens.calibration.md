---
id: lens.calibration
title: 校准体检：模型说 90% 把握时，真的有 90% 对吗
kind: lens
family: 校准与不确定性
tags: [calibration, ECE, reliability diagram, dataset shift]
applies_to: [classification, segmentation]
cost: 分钟级
sources:
- title: On Calibration of Modern Neural Networks
  venue: ICML
  year: 2017
- title: Can You Trust Your Model's Uncertainty? Evaluating Predictive Uncertainty Under Dataset Shift
  venue: NeurIPS
  year: 2019
status: seed
scope: seed
---

## 什么时候用
结果要用于决策、筛查或转人工；跨来源部署；类别不平衡。

## 最小做法
1. 画可靠性图，算 ECE（注明分箱方式）。
2. 分来源、分类别分别计算。
3. 先试温度缩放（fix.temperature-scaling），看问题是否消失。

## 看什么信号
- 分布内校准好、分布外严重过度自信：温度缩放修不好，是值得研究的痛点。

## 常见误读
- ECE 依赖分箱，样本少时不稳；同时报告 Brier 分数或 NLL。

## 相关条目
fix.temperature-scaling、lens.selective-prediction
