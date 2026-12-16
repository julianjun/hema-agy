---
id: lens.tta-vote
title: 增强投票是否互相抵消
kind: lens
tags: [分类, 域泛化, 推理与决策]
applies_to: [classification, domain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Augmentation as Feature Manipulation
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/shen22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
测试时合并多个视图。

## 最小做法
分别统计单视图、概率平均和多数表决的改对与改错。

## 看什么信号
净收益小也可能掩盖大量双向翻转。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
