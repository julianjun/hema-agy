---
id: fix.input-normalization
title: 输入归一化：直方图匹配、标准化、颜色/强度归一化
kind: fix
tags: [normalization, histogram matching, standardization]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟到小时级
sources:
- title: Arbitrary Style Transfer in Real-Time With Adaptive Instance Normalization
  venue: ICCV
  year: 2017
  url: "https://openaccess.thecvf.com/content_iccv_2017/html/Huang_Arbitrary_Style_Transfer_ICCV_2017_paper.html"
  note: 借鉴通道统计量对齐，本文讨论的是特征层。这里的输入对照只检验低阶统计，不等同复现。
status: seed
scope: seed
---

## 什么时候用
痛点与来源、设备、采集条件有关。

## 最小做法
1. 试全局标准化、逐图标准化、直方图匹配到参考来源、领域常用的归一化方法。
2. 看痛点子群和跨来源指标。

## 看什么信号
- 归一化后来源仍可预测、跨来源掉点仍大：差异不只在低层统计量。

## 常见误读
- 归一化参考图的选择会影响结果，要报告并换几个参考。

## 相关条目
lens.site-signature
