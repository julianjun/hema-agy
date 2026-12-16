---
id: pattern.interference-chain
title: 从遗忘追到任务顺序
kind: pattern
tags: [持续学习, 追溯影响]
applies_to: [continual]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Addressing Catastrophic Forgetting in Few-Shot Problems
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/yap21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
最终旧任务表现低。

## 最小做法
对两个相邻学习阶段交换顺序，给相同步数，比旧任务损失跃迁。

## 看什么信号
谁最后学谁都赢提示通用近因。
