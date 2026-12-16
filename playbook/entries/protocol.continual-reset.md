---
id: protocol.continual-reset
title: 每条流从相同状态出发
kind: protocol
tags: [持续学习, 可信比较]
applies_to: [continual]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Efficient Test-Time Model Adaptation without Forgetting
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/niu22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
持续更新结果需复现。

## 最小做法
保存初始权重、优化器和统计量，重放顺序并对照全重置。

## 看什么信号
清权重仍有差异时查缓存。
