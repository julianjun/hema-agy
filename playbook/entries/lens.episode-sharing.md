---
id: lens.episode-sharing
title: 相同增强参数带来任务捷径吗
kind: lens
tags: [小样本迁移, 增强副作用]
applies_to: [fewshot]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Augmentation for Meta-Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/ni21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
支持与查询都增强。

## 最小做法
独立或共享随机变换种子，比较固定查询错误。

## 看什么信号
只在共享时提高提示人为相似性。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
