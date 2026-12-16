---
id: lens.near-duplicate-leakage
title: 泄漏体检：测试集里有没有训练集的近重复或同一个体
kind: lens
family: 数据与标签
tags: [leakage, duplicates, split]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟到小时级（嵌入 + 最近邻）
sources:
- title: Do ImageNet Classifiers Generalize to ImageNet?
  venue: ICML
  year: 2019
- title: Leakage and the reproducibility crisis in machine-learning-based science
  venue: Patterns
  year: 2023
  note: 跨学科泄漏类型汇总
status: seed
scope: seed
---

## 什么时候用
结果好得可疑；数据来自同一个体的多张图、视频帧或切片；公开数据集来源不明。

## 最小做法
1. 用任意预训练模型提取嵌入，找每个测试样本在训练集里的最近邻。
2. 人工看相似度最高的 50 对。
3. 检查划分单位：是否按个体、病例、视频、场景划分，而不是按图划分。
4. 去掉近重复后重算指标。

## 看什么信号
- 去重后指标明显下降：原结论部分来自记忆而非泛化。
- 同一个体跨训练和测试：任何“泛化”结论都不可信。

## 常见误读
- 相似 ≠ 重复。同一类别本来就相似，要以“同一实体”而非“看起来像”判断。

## 相关条目
pitfall.split-unit-leakage
