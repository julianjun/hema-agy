---
id: fix.resolution-alignment
title: 尺度对齐：按物理尺寸重采样、测试时调分辨率
kind: fix
tags: [resolution, rescaling, physical scale]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟到小时级
sources:
- title: Fixing the train-test resolution discrepancy
  venue: NeurIPS
  year: 2019
status: seed
scope: seed
---

## 什么时候用
来源之间放大倍数或像素间距不同；尺度扫描发现最佳分辨率不一致。

## 最小做法
1. 按物理尺寸把所有来源重采样到同一尺度。
2. 或测试时选最佳分辨率。

## 看什么信号
- 尺度对齐后差距消失：痛点只是预处理问题。

## 常见误读
- 物理尺寸元数据可能缺失或错误，要抽查。

## 相关条目
lens.resolution-scale-sweep
