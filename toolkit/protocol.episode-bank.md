---
id: protocol.episode-bank
title: 共用任务清单
kind: protocol
tags: [小样本迁移, 可信比较]
applies_to: [fewshot]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Data Augmentation for Meta-Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/ni21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
候选算法任务抽样不同。

## 最小做法
冻结每组支持与查询索引及类顺序，按同任务差值比较。

## 看什么信号
无配对时不要套用配对区间。
