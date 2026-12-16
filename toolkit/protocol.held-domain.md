---
id: protocol.held-domain
title: 源内模拟未见来源
kind: protocol
tags: [域泛化, 可信比较]
applies_to: [domain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "WILDS: A Benchmark of in-the-Wild Distribution Shifts"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/koh21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
源端至少三个组域。

## 最小做法
交替留一开发域选配置，最终外域只在协议锁定后评估。

## 看什么信号
内部排名不一致时先报告不稳定。
