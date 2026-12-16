---
id: fix.source-balanced
title: 每来源等权
kind: fix
tags: [域泛化, 简单对照]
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
大库支配源训练。

## 最小做法
同一冻结表示上按来源倒频率重训线性头，匹配更新次数。

## 看什么信号
提升只对最小域有效时不外推。
