---
id: lens.calibration-size
title: 校准池需要多大
kind: lens
tags: [域泛化, 分类, 规模与数据量]
applies_to: [domain, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Modular Conformal Calibration
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/marx22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 规模与数据量
---

## 什么时候用
校准样本少。

## 最小做法
固定评估集，重复按组抽不同大小校准池，记录覆盖波动。

## 看什么信号
平均正确但下分位不稳时标出风险。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
