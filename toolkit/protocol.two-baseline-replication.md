---
id: protocol.two-baseline-replication
title: 两个 baseline 同向复现
kind: protocol
tags: [replication, systematic]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Shortcut learning in deep neural networks
  venue: Nature Machine Intelligence
  year: 2020
status: seed
scope: seed
---

## 什么时候用
把一个发现升级为痛点之前。

## 最小做法
1. 在至少两个强 baseline（最好跨代，如前一年和后一年的代表方法）上做同样的实验。
2. 若有第二个数据集，再复现一次。

## 看什么信号
- 两代 baseline 同样有问题：说明问题没有随领域进步自然消失。

## 常见误读
- 只在一个 baseline 上出现的，可能是该实现的缺陷。

## 相关条目
lens.error-overlap
