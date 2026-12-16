---
id: lens.resolution-scale-sweep
title: 尺度与分辨率扫描：训练和测试的目标大小一致吗
kind: lens
family: 不变性与扰动
tags: [resolution, scale, train-test discrepancy, crop]
applies_to: [classification, segmentation, detection, representation]
cost: 小时级
sources:
- title: Fixing the train-test resolution discrepancy
  venue: NeurIPS
  year: 2019
status: seed
scope: seed
---

## 什么时候用
数据来源不同导致放大倍数、像素间距、目标尺寸不同；裁剪策略在训练与测试时不同。

## 最小做法
1. 测试时把输入缩放到多个分辨率，画指标曲线。
2. 统计目标在训练集与测试集中的表观尺寸分布。
3. 对比“训练时随机裁剪 vs 测试时中心裁剪”带来的尺寸差。

## 看什么信号
- 最佳测试分辨率不等于训练分辨率：存在尺度失配。
- 不同来源最佳分辨率不同：物理尺度没有对齐，是潜在痛点。

## 常见误读
- 缩放也改变了插值伪影和视野，结论需用原生分辨率样本复核。

## 相关条目
fix.resolution-alignment
