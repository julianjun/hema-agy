---
id: lens.temporal-jitter
title: 逐帧增强制造假运动吗
kind: lens
tags: [视频, 增强副作用]
applies_to: [video]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Is Space-Time Attention All You Need for Video Understanding?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/bertasius21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
- title: Data Augmentation as Feature Manipulation
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/shen22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
视频管线随机裁图。

## 最小做法
同一片段锁定或独立抽取每帧增强参数，统计静态区帧差和翻转率。

## 看什么信号
只在独立参数闪烁时查时间一致性。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
