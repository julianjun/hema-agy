---
id: lens.maturation-continuum
title: 成熟连续谱：相邻发育阶段之间的错误是不是主要错误
kind: lens
family: 错误结构
tags: [maturation, ordinal, continuum, granulocyte]
applies_to: [classification]
cost: 分钟级
sources:
- title: "Making Better Mistakes: Leveraging Class Hierarchies with Deep Networks"
  venue: CVPR
  year: 2020
status: seed
scope: seed
---

## 什么时候用
类别是连续发育过程的离散切分；专家之间在相邻阶段本身就有分歧。

## 最小做法
1. 按发育顺序排列混淆矩阵。
2. 统计相邻阶段错误与远距离错误的比例。
3. 若有多位专家标注，比较模型与专家间的一致性。

## 看什么信号
- 模型错误多在相邻阶段且与专家分歧模式一致：评测该用有序指标。
- 出现远距离错误：更值得深挖。

## 常见误读
- 相邻错误并不都是“合理错误”，临床上部分相邻阶段的区分有意义，需查领域资料。

## 相关条目
lens.confusion-structure
