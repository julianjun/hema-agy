---
id: lens.corruption-sweep
title: 退化扫描：按强度分级加噪声、模糊、压缩、亮度变化
kind: lens
family: 不变性与扰动
tags: [robustness, corruption, severity curve]
applies_to: [classification, segmentation, detection, representation]
cost: 小时级
sources:
- title: Benchmarking Neural Network Robustness to Common Corruptions and Perturbations
  venue: ICLR
  year: 2019
status: seed
scope: seed
---

## 什么时候用
真实部署会遇到成像质量变化；想知道哪类退化最致命、在什么强度崩溃。

## 最小做法
1. 选与真实场景相关的退化类型（不要照搬全部 15 种）。
2. 每种 5 档强度，画指标-强度曲线。
3. 对比多个 baseline 的曲线形状而非单点。

## 看什么信号
- 某类退化在很低强度就崩：比“平均鲁棒性”更有说服力。
- 不同 baseline 在同一退化上同样崩：系统性问题。

## 常见误读
- 合成退化 ≠ 真实退化。要用真实低质量样本核对一次。

## 相关条目
lens.behavioral-tests、fix.augmentation-battery
