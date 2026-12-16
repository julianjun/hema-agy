---
id: lens.loss-concentration
title: 哪些样本拿走更新预算
kind: lens
tags: [标签噪声, 长尾, 优化与损失曲面]
applies_to: [noise, longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Asymmetric Loss Functions for Learning with Noisy Labels
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/zhou21f.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 优化与损失曲面
---

## 什么时候用
损失分布有长尾。

## 最小做法
分层算最高百分之一样本占总损失和末层梯度范数的比例。

## 看什么信号
高损失低梯度时别误称主导更新。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
