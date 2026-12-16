---
id: tool.confusion-flow
title: 归一化错误流向图
kind: tool
tags: [长尾, 分析工具]
applies_to: [longtail]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Confusion-Aware Spectral Regularizer for Long-Tailed Recognition
  year: 2026
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2026/html/Zhu_Confusion-Aware_Spectral_Regularizer_for_Long-Tailed_Recognition_CVPR_2026_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
类别过多难读混淆矩阵。

## 最小做法
只画超出独立边际期望且留出组复现的有向边。

## 看什么信号
高频类大边不一定有超额混淆。
