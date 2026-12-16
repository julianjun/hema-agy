---
id: pitfall.pretraining-test-overlap
title: 预训练数据与评测数据同源：基础模型的“泛化”可能是见过
kind: pitfall
tags: [foundation model, contamination, leakage, public datasets]
applies_to: [representation]
cost: "—"
sources:
- title: Leakage and the reproducibility crisis in machine-learning-based science
  venue: Patterns
  year: 2023
status: seed
scope: seed
---

## 什么时候用
基础模型用多个公开数据集预训练，又在公开数据集上评测。

## 最小做法
1. 列出预训练数据集清单与评测数据集清单，逐一核对是否同源（同一机构、同一批次、同一个体）。
2. 用近重复检测查图像级重叠。
3. 只在完全未见来源上重算结论。

## 看什么信号
- 在未见来源上优势缩小：原评测高估了泛化。

## 常见误读
- 即使图像不重叠，同一机构同一流程也算同源。

## 相关条目
lens.near-duplicate-leakage、lens.leave-one-domain-out
