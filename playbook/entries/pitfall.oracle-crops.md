---
id: pitfall.oracle-crops
title: 真值裁剪掩盖检测损失
kind: pitfall
tags: [检测, 常见误判]
applies_to: [detection]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: What Makes for End-to-End Object Detection?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/sun21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
分类依赖前置检测。

## 最小做法
把真值框、匹配成功框与全部真实目标三种分母分开。

## 看什么信号
只在成功框上高分不能代表端到端。
