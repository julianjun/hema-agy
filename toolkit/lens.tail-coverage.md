---
id: lens.tail-coverage
title: 新增数据帮了哪些类别
kind: lens
tags: [长尾, 规模与数据量]
applies_to: [longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Confusion-Aware Spectral Regularizer for Long-Tailed Recognition
  year: 2026
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2026/html/Zhu_Confusion-Aware_Spectral_Regularizer_for_Long-Tailed_Recognition_CVPR_2026_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 规模与数据量
---

## 什么时候用
有多批数据。

## 最小做法
按类独立组数而非全库规模重画学习曲线。

## 看什么信号
新增多为头类时总体增益不能代表尾类。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
