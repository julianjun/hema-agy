---
id: lens.tail-to-head
title: 长尾错向哪里流
kind: lens
tags: [长尾, 分类, 错误结构]
applies_to: [longtail, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Confusion-Aware Spectral Regularizer for Long-Tailed Recognition
  year: 2026
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2026/html/Zhu_Confusion-Aware_Spectral_Regularizer_for_Long-Tailed_Recognition_CVPR_2026_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 错误结构
---

## 什么时候用
各类频率悬殊。

## 最小做法
按真实类归一混淆，比较尾到头错误和按预测边际抽样的零分布。

## 看什么信号
超出频率预期才支持额外偏好。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
