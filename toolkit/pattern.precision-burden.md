---
id: pattern.precision-burden
title: 从相同准确率追到复核负担
kind: pattern
tags: [分类, 长尾, 追溯影响]
applies_to: [classification, longtail]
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
部署基率与训练不同。

## 最小做法
锁定阈值，把每类误报率投到两种明确基率，折算每千例误报。

## 看什么信号
若敏感度随环境也在变，不能只换先验。
