---
id: fix.pre-nms-limit
title: 扩展候选截断上限
kind: fix
tags: [检测, 简单对照]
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
高密度图有遗漏。

## 最小做法
复用相同候选分数，只放宽截断数，记录额外耗时。

## 看什么信号
新增框几乎全重复时到此为止。
