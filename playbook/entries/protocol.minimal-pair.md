---
id: protocol.minimal-pair
title: 最小对照：一次只改一件事
kind: protocol
tags: [ablation, controlled experiment]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Deep Residual Learning for Image Recognition
  venue: CVPR
  year: 2016
status: seed
scope: seed
---

## 什么时候用
验证任何因果解释。

## 最小做法
1. 找到只在被怀疑因素上不同的一对设置。
2. 其余全部锁定（种子、数据、预处理、训练长度）。
3. 多种子重复。

## 看什么信号
- 只改一个因素就复现了差异：解释可信。

## 常见误读
- 同时改两件事的对比无法归因。

## 相关条目
lens.seed-variance
