---
id: fix.anchor-replay
title: 固定小型回放缓存
kind: fix
tags: [持续学习, 简单对照]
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
允许保留旧样本。

## 最小做法
按类等量保留训练锚点，等更新预算比较有无回放。

## 看什么信号
看旧任务恢复同时核查新任务损失。
