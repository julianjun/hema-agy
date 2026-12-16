---
id: lens.stream-carry
title: 预测依赖先前批次吗
kind: lens
tags: [持续学习, 域泛化, 推理与决策]
applies_to: [continual, domain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Efficient Test-Time Model Adaptation without Forgetting
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/niu22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
有状态推理。

## 最小做法
同一锚点分别置于异域流后和重置状态，关闭梯度作对照。

## 看什么信号
重置消除偏差说明结果依赖历史。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
