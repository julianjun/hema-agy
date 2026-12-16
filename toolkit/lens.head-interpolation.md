---
id: lens.head-interpolation
title: 两个解之间有没有损失高墙
kind: lens
tags: [分类, 小样本迁移, 优化与损失曲面]
applies_to: [classification, fewshot]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Sharp Minima Can Generalize For Deep Nets
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/dinh17b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 优化与损失曲面
---

## 什么时候用
固定骨干有两个分类头。

## 最小做法
对齐类别索引后线性插值头权重，分别画训练与开发损失。

## 看什么信号
交叉熵线性头出现高墙先查非线性和状态。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
