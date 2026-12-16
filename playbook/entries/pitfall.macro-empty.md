---
id: pitfall.macro-empty
title: 缺类折被静默忽略
kind: pitfall
tags: [分类, 长尾, 常见误判]
applies_to: [classification, longtail]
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
小组没有某类样本。

## 最小做法
同时列各折支持数和固定类表的汇总混淆，注明未定义项。

## 看什么信号
按出现类别取均值可能高估少数类。
