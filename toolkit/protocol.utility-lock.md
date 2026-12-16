---
id: protocol.utility-lock
title: 锁定误判代价
kind: protocol
tags: [分类, 可信比较]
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
操作点要落地。

## 最小做法
预先给出正负例代价区间，在开发组定阈值后冻结。

## 看什么信号
代价小变就换优胜者时列条件结论。
