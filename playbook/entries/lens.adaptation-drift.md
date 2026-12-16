---
id: lens.adaptation-drift
title: 在线更新会偏向最近一批吗
kind: lens
tags: [持续学习, 域泛化, 训练动态]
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
family: 训练动态
---

## 什么时候用
模型在推理时更新。

## 最小做法
独立开发流顺序与逆序重播，间隔插入固定只读锚点。

## 看什么信号
重置后恢复支持状态累积效应。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
