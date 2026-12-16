---
id: pitfall.slide-level-leakage
title: 同一张涂片或同一个体的细胞跨了训练与测试
kind: pitfall
tags: [patient-level split, slide, leakage]
applies_to: [classification]
cost: "—"
sources:
- title: Leakage and the reproducibility crisis in machine-learning-based science
  venue: Patterns
  year: 2023
status: seed
scope: seed
---

## 什么时候用
单细胞数据集常按细胞随机划分。

## 最小做法
1. 查数据集是否提供个体或涂片编号。
2. 有则按个体分组划分重算；没有则在结论里注明风险。

## 看什么信号
- 按个体划分后指标明显下降：原结论偏乐观。

## 常见误读
- 公开数据集缺个体编号时，不能声称个体级泛化。

## 相关条目
pitfall.split-unit-leakage
