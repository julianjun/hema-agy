---
id: pattern.tail-cost
title: 从尾类均值追到最常见漏项
kind: pattern
tags: [长尾, 追溯影响]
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
宏平均改善但使用方仍受损。

## 最小做法
用固定业务权重列各类漏失贡献，按同频对照。

## 看什么信号
影响只来自权重选择时给敏感性范围。
