---
id: lens.rare-learning
title: 尾类何时停止进步
kind: lens
tags: [长尾, 训练动态]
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
family: 训练动态
---

## 什么时候用
有多轮分类快照。

## 最小做法
按已见独立样本数重排头尾类召回曲线。

## 看什么信号
对齐曝光后差距仍在才考虑类别难度。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
