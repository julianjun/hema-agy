---
id: pattern.noise-as-boundary
title: 从疑似噪声追到缺失分类规则
kind: pattern
tags: [标签噪声, 追溯影响]
applies_to: [noise]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "Understanding Instance-Level Label Noise: Disparate Impacts and Treatments"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/liu21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
复核反复分歧。

## 最小做法
把争议对按连续属性排序，检查标注者分界与模型分界。

## 看什么信号
存在多套有效边界时避免当成模型错误。
