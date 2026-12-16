---
id: pitfall.tail-counting
title: 增强样本让尾类看似充足
kind: pitfall
tags: [长尾, 常见误判]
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
数据经过重采样。

## 最小做法
按原始对象追溯有效类别规模，另列重复曝光。

## 看什么信号
独立样本没变时不可宣称覆盖变广。
