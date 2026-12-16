---
id: lens.old-task-rebound
title: 旧任务会自己恢复吗
kind: lens
tags: [持续学习, 训练动态]
applies_to: [continual]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Kernel Continual Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/derakhshani21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 训练动态
---

## 什么时候用
具备多阶段快照。

## 最小做法
用冻结旧任务集画逐阶段轨迹，区分历史最佳与最终差。

## 看什么信号
短时波动后恢复不能算持续遗忘。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
