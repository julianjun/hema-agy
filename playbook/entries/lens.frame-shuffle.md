---
id: lens.frame-shuffle
title: 动作还是静态背景
kind: lens
tags: [视频, 不变性与扰动]
applies_to: [video]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Is Space-Time Attention All You Need for Video Understanding?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/bertasius21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 不变性与扰动
---

## 什么时候用
动作依赖时序。

## 最小做法
同一片段保留帧集合，比较原序、乱序和单帧重复。

## 看什么信号
时间无关类别作负对照，全部下降可能来自分布破坏。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
