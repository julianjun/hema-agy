---
id: fix.balanced-head
title: 等类预算重拟合分类头
kind: fix
tags: [长尾, 简单对照]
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
骨干冻结且类别失衡。

## 最小做法
保留原头，用每类相同曝光训练副本，锁总更新数。

## 看什么信号
尾类增益换来头类大损失时公开两端。
