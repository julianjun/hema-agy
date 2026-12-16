---
id: pattern.artifact-is-mechanism
title: 大家忽略的伪影，其实是一个机制
kind: pattern
tags: [motivation, artifact, anomaly]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Vision Transformers Need Registers
  venue: ICLR
  year: 2024
  note: outstanding paper
status: seed
scope: seed
---

## 什么时候用
可视化里有“看起来像噪声”的东西，而所有人都默认它无害。

## 最小做法
1. 不要先解释它，先量化它：出现频率、位置、与什么因素相关。
2. 问它在模型里“替谁干活”：去掉它、遮住它、换掉它会怎样。
3. 找到它的功能后，给它一个正式的位置（新 token、新通道、新约束），再看伪影是否消失、下游是否变好。

## 看什么信号
- 伪影可以被一个简单统计量稳定刻画，并且与下游退化相关。

## 常见误读
- 不要把“读过的论文里有这个现象”当成“我们数据里也有”。先测。

## 相关条目
lens.attention-artifacts
