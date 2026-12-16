---
id: lens.latent-coupling
title: 控制一个属性牵动了哪些其他属性
kind: lens
tags: [生成, 可解释性, 特征归因与反事实]
applies_to: [generation, explain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: A Language for Counterfactual Generative Models
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/tavares21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
有条件生成接口。

## 最小做法
固定潜码仅切换一个条件，盲评目标属性与旁属性。

## 看什么信号
旁属性随之变化时先查训练共现与评价器耦合。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
