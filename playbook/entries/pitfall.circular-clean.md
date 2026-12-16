---
id: pitfall.circular-clean
title: 用自身预测清洗自身考题
kind: pitfall
tags: [标签噪声, 常见误判]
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
评估剔除了疑似错标。

## 最小做法
保留原始分母，另请独立方盲审争议集。

## 看什么信号
删除模型难例后的成绩不能替代原结果。
