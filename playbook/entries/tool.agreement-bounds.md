---
id: tool.agreement-bounds
title: 分歧样本的性能上下界
kind: tool
tags: [标签噪声, 分析工具]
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
参考标签存在多个可接受值。

## 最小做法
按最严与最宽匹配分别计分，并列一致子集。

## 看什么信号
排序落在重叠区间时不强判优劣。
