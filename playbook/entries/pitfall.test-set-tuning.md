---
id: pitfall.test-set-tuning
title: 在测试集上做了选择：调参、选模型、选阈值、选切片
kind: pitfall
tags: [leakage, selection bias, evaluation]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Leakage and the reproducibility crisis in machine-learning-based science
  venue: Patterns
  year: 2023
status: seed
scope: seed
---

## 什么时候用
所有探索与诊断。探索阶段反复看测试集，最后的结论就不干净。

## 最小做法
1. 探索用验证集或训练集的交叉验证。
2. 留一份从不打开的测试集，只在痛点确认后用一次。
3. 在实验登记里写清每个数用的是哪份数据。

## 看什么信号
- 发现只在被反复查看的数据上成立、在留出数据上消失：选择偏差。

## 常见误读
- “只看了一下”也算看过。

## 相关条目
lens.slice-discovery
