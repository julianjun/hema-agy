---
id: lens.cell-scale-check
title: 物理尺度核对：不同数据集的放大倍数和像素尺寸是否一致
kind: lens
family: 不变性与扰动
tags: [magnification, pixel size, scale, cell size]
applies_to: [classification, representation]
cost: 分钟级
sources:
- title: Fixing the train-test resolution discrepancy
  venue: NeurIPS
  year: 2019
status: seed
scope: seed
---

## 什么时候用
细胞大小本身是诊断线索（如红细胞大小异常）；不同数据集裁剪和放大方式不同。

## 最小做法
1. 统计各数据集中同一类细胞的像素直径分布。
2. 按物理尺寸换算后再比较。
3. 测试时做尺度扫描，看最佳尺度是否因数据集而异。

## 看什么信号
- 同类细胞的像素尺寸差异大且影响预测：尺度未对齐，可能让模型把“大小”当来源线索。

## 常见误读
- 元数据里的放大倍数可能不准，抽查有标尺的图像。

## 相关条目
lens.resolution-scale-sweep
