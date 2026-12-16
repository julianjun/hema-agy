---
id: lens.effective-rank
title: 有效秩与维度坍缩：表征是否只用了很少几个方向
kind: lens
family: 表征几何
tags: [effective rank, dimensional collapse, self-supervised, eigenvalues]
applies_to: [representation]
cost: 分钟级
sources:
- title: "RankMe: Assessing the Downstream Performance of Pretrained Self-Supervised Representations by Their Rank"
  venue: ICML
  year: 2023
- title: Understanding Dimensional Collapse in Contrastive Self-supervised Learning
  venue: ICLR
  year: 2022
status: seed
scope: seed
---

## 什么时候用
自监督或预训练表征；怀疑某些类别或来源被挤到少数维度；想不用标签评估表征质量。

## 最小做法
1. 计算特征协方差的奇异值谱，画对数尺度曲线。
2. 计算有效秩（谱熵的指数）。
3. 分类别、分来源分别计算，比较。

## 看什么信号
- 某些子群的有效秩明显更低：这些子群在表征中被压缩，下游难区分。

## 常见误读
- 有效秩高不等于好，噪声也会撑高秩，需结合下游性能。

## 相关条目
lens.representation-similarity
