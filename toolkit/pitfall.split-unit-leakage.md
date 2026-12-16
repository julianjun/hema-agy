---
id: pitfall.split-unit-leakage
title: 划分单位错误：同一个体、同一场景、同一视频跨了训练和测试
kind: pitfall
tags: [leakage, split, patient-level, group split]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Leakage and the reproducibility crisis in machine-learning-based science
  venue: Patterns
  year: 2023
status: seed
scope: seed
---

## 什么时候用
一个实体有多张图、多帧、多切片、多次采集。

## 最小做法
1. 确认划分按实体（个体、病例、场景、视频）进行。
2. 用分组交叉验证。

## 看什么信号
- 按图划分与按实体划分结果差距大：前者高估。

## 常见误读
- 公开数据集的官方划分也可能有此问题。

## 相关条目
lens.near-duplicate-leakage
