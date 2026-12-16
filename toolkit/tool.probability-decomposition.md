---
id: tool.probability-decomposition
title: 把概率误差拆为校准与区分
kind: tool
tags: [分类, 分析工具]
applies_to: [classification]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
两个分类器准确率接近。

## 最小做法
固定分箱，列各箱平均概率、真实频率、样本量，另报逐例平方损失。

## 看什么信号
箱内相消时用更细分箱复查。
