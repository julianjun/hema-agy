---
id: tool.transfer-table
title: 阶段与任务成绩矩阵
kind: tool
tags: [持续学习, 分析工具]
applies_to: [continual]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Kernel Continual Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/derakhshani21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
有连续任务快照。

## 最小做法
按学习阶段和评价任务排表，分列向前迁移与历史最佳回落。

## 看什么信号
不同任务难度不得直接混成一个趋势。
