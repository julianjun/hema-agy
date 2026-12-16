---
id: protocol.frequency-bins
title: 固定头中尾划分
kind: protocol
tags: [长尾, 可信比较]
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
不同方法会重采训练样本。

## 最小做法
从原始训练集一次确定频率组，记录每组类别与样本数。

## 看什么信号
每法自行划分会改变比较对象。
