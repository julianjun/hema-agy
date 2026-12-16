---
id: lens.representation-similarity
title: 表征相似度：两个模型、两层、两个来源的表征有多像
kind: lens
family: 表征几何
tags: [CKA, representation similarity, layer analysis]
applies_to: [representation]
cost: 分钟级
sources:
- title: Similarity of Neural Network Representations Revisited
  venue: ICML
  year: 2019
status: seed
scope: seed
---

## 什么时候用
比较不同预训练、不同代 baseline、不同来源数据在各层的表征差异；定位差异出现在哪一层。

## 最小做法
1. 在同一批样本上提取各层特征。
2. 计算线性 CKA 矩阵（层 × 层，或模型 × 模型）。
3. 同一模型下，分来源计算 CKA，看来源差异在哪一层最大。

## 看什么信号
- 来源差异在浅层大、深层小：后续层在消除来源信号。反之则在放大。

## 常见误读
- CKA 对大幅度主成分敏感，少数异常维度可能主导结果（见 lens.attention-artifacts）。

## 相关条目
lens.attention-artifacts、lens.effective-rank
