---
id: lens.metric-sanity
title: 指标体检：这个指标衡量的是我们真正关心的东西吗
kind: lens
family: 评测口径
tags: [metrics, validation, evaluation pitfalls]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟级
sources:
- title: "Metrics reloaded: recommendations for image analysis validation"
  venue: Nature Methods
  year: 2024
- title: Understanding metric-related pitfalls in image analysis validation
  venue: Nature Methods
  year: 2024
status: seed
scope: seed
---

## 什么时候用
沿用前人指标；类别不平衡；目标大小差异大；真实使用场景关心的错误类型和指标不一致。

## 最小做法
1. 写下真实场景最在意的错误（漏检、误报、错分到某类）。
2. 对照指标的定义，看它对这类错误是否敏感。
3. 构造几个小例子，演示同一指标下真实代价不同的情况。

## 看什么信号
- 指标对关键错误不敏感：可以写成“现有评测掩盖了问题”，这本身就是痛点或贡献。

## 常见误读
- 换指标要有领域依据，不能为了让自己方法好看而换。

## 相关条目
pitfall.mean-hides-slices、lens.confusion-structure
