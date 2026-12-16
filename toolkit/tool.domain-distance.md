---
id: tool.domain-distance
title: 参考来源距离分位尺
kind: tool
tags: [域泛化, 分析工具]
applies_to: [domain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Out-of-Distribution Detection with Deep Nearest Neighbors
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/sun22d.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
- title: "WILDS: A Benchmark of in-the-Wild Distribution Shifts"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/koh21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
需要衡量外部样本新颖度。

## 最小做法
用源留出样本标定最近邻距离百分位，再投影其他域。

## 看什么信号
未知域距离大但错误不涨时不能作风险分。
