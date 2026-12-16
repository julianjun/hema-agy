---
id: pitfall.best-sample
title: 只展示挑出的生成样例
kind: pitfall
tags: [生成, 常见误判]
applies_to: [generation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Understanding Noise Injection in GANs
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/feng21g.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
每个条件生成多次。

## 最小做法
固定次数，报告首次、典型和择优结果及选择器成本。

## 看什么信号
只在择优时提升依赖额外筛选。
