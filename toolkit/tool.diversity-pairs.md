---
id: tool.diversity-pairs
title: 条件内外距离表
kind: tool
tags: [生成, 分析工具]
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
生成样本外观相似。

## 最小做法
各条件等量抽对，比较条件内、条件间和真实样本内距离。

## 看什么信号
特征提取器忽略某属性时换量尺。
