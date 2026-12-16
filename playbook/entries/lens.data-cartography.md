---
id: lens.data-cartography
title: 数据地图：哪些样本容易、哪些模糊、哪些学不会
kind: lens
family: 数据与标签
tags: [training dynamics, hard examples, ambiguity]
applies_to: [classification, segmentation, detection, representation]
cost: 一次训练（记录每个 epoch 的样本级预测）
sources:
- title: "Dataset Cartography: Mapping and Diagnosing Datasets with Training Dynamics"
  venue: EMNLP
  year: 2020
status: seed
scope: seed
---

## 什么时候用
想知道模型的错误来自数据本身的难度还是学习失败；想挑出值得人工看的样本。

## 最小做法
1. 训练时记录每个样本每个 epoch 对真实标签的预测概率。
2. 计算均值（confidence）与标准差（variability）。
3. 画二维散点：易学（高均值低方差）、模糊（高方差）、难学（低均值低方差）。
4. 按类别、来源、子群上色。

## 看什么信号
- 某个来源或子群整体落在难学区：数据分布问题。
- 模糊区样本占比随 baseline 变化很大：不同模型学到的东西不同，值得对比。

## 常见误读
- 难学区里混着错标样本，需配合标签体检。
- 曲线依赖训练配方，换学习率会变，比较时固定配方。

## 相关条目
lens.label-noise-audit、lens.forgetting-events
