---
id: lens.attention-artifacts
title: 注意力与特征伪影：有没有少数“异常高范数”的 token 或通道
kind: lens
family: 表征几何
tags: [vision transformer, registers, high-norm tokens, artifacts]
applies_to: [representation, segmentation, detection]
cost: 分钟级
sources:
- title: Vision Transformers Need Registers
  venue: ICLR
  year: 2024
  note: outstanding paper
status: seed
scope: seed
---

## 什么时候用
ViT 类骨干；注意力图或特征图出现与内容无关的亮点；密集预测效果比分类差。

## 最小做法
1. 统计每个 patch token 输出特征的范数分布。
2. 找出范数异常高的 token，看它们在图像中的位置是否落在低信息背景区。
3. 可视化注意力图，看是否被这些 token 吸走。

## 看什么信号
- 少数高范数 token 落在背景并吸走注意力：这是已知现象的一个实例，可借“register”思路；若在新条件下表现不同，就是新发现。

## 常见误读
- 先确认现象在你的数据上存在且影响下游，再引用这篇；不要因为读过就假设存在。

## 相关条目
pattern.artifact-is-mechanism
