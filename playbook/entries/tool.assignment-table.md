---
id: tool.assignment-table
title: 一对一匹配台账
kind: tool
tags: [检测, 分析工具]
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
密集物体存在多对多覆盖。

## 最小做法
对每个真值保留首个命中排名、重复数和竞争目标数。

## 看什么信号
贪心与全局匹配结果不同提示评价依赖。
