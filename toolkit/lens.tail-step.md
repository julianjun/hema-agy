---
id: lens.tail-step
title: 头类一步会损害尾类吗
kind: lens
tags: [长尾, 优化与损失曲面]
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
family: 优化与损失曲面
---

## 什么时候用
有冻结特征可快速重训头。

## 最小做法
复制同一头，用头类和均衡开发训练批分别走一步，交叉看留出损失。

## 看什么信号
同类损失也升高时先查步长。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
