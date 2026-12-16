---
id: lens.spurious-group
title: 最差子群：平均精度高，但某个“属性 × 类别”组合是不是很差
kind: lens
family: 捷径与混杂
tags: [worst-group, spurious correlation, subgroup]
applies_to: [classification, detection, segmentation]
cost: 分钟级（需要分组属性）
sources:
- title: Distributionally Robust Neural Networks for Group Shifts
  venue: ICLR
  year: 2020
- title: Hidden Stratification Causes Clinically Meaningful Failures in Machine Learning for Medical Imaging
  venue: ACM CHIL
  year: 2020
status: seed
scope: seed
---

## 什么时候用
数据里存在与标签相关但不该依赖的属性（来源、设备、人口学、采集条件）；平均指标掩盖了少数群体。

## 最小做法
1. 列出所有可得的元数据属性。
2. 按“属性 × 类别”分组，计算每组指标与样本数。
3. 报告平均、最差组、组间差距，附置信区间。
4. 没有属性时，用 lens.slice-discovery 自动找子群。

## 看什么信号
- 最差组远低于平均，且该组在训练集中占比小：典型的伪相关痛点。

## 常见误读
- 小组的指标方差大，必须给置信区间或 bootstrap，否则可能只是噪声。

## 相关条目
lens.slice-discovery、fix.reweight-resample、fix.last-layer-retrain
