---
id: pattern.missed-before-score
title: 从最终漏检追到候选可达性
kind: pattern
tags: [检测, 追溯影响]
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
换分类器仍漏同批对象。

## 最小做法
按真值框最大候选重叠率估计可达召回，再对照真实召回。

## 看什么信号
上界已低时分类器无法独自修复。
