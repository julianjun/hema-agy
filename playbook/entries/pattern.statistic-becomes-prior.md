---
id: pattern.statistic-becomes-prior
title: 在大量数据上观察到一个简单统计规律，把它变成先验
kind: pattern
tags: [motivation, prior, statistics]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Single Image Haze Removal Using Dark Channel Prior
  venue: CVPR
  year: 2009
  note: best paper
status: seed
scope: seed
---

## 什么时候用
问题欠定；数据里可能存在某种稳定的统计规律，但没人系统统计过。

## 最小做法
1. 在大量真实样本上统计候选量的分布。
2. 找到在“正常”样本上稳定、在“问题”样本上偏离的量。
3. 用这个偏离来估计未知量，或把稳定性写成约束。

## 看什么信号
- 统计规律在多个来源上稳定，且与问题程度单调相关。

## 常见误读
- 统计规律可能只是采集流程的副产品；要在不同来源上复核。
