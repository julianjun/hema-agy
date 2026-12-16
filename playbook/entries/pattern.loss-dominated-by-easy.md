---
id: pattern.loss-dominated-by-easy
title: 训练信号被大量容易样本淹没
kind: pattern
tags: [motivation, imbalance, loss]
applies_to: [detection, segmentation, classification]
cost: "—"
sources:
- title: Focal Loss for Dense Object Detection
  venue: ICCV
  year: 2017
  note: best student paper
status: seed
scope: seed
---

## 什么时候用
前景远少于背景、正样本远少于负样本、难例很少；一阶段方法比两阶段差。

## 最小做法
1. 统计训练中损失的来源：容易负样本贡献了多少梯度。
2. 证明“差距来自这个不平衡”而不是别的结构差异（如两阶段的采样器起到了重平衡作用）。
3. 用最简单的方式（损失重加权）消除不平衡，看差距是否消失。

## 看什么信号
- 一个统计量（例如容易样本的损失占比）就能解释两类方法的差距。

## 常见误读
- 要先试 fix.reweight-resample 等简单办法，说明它们为什么不够。

## 相关条目
fix.reweight-resample
