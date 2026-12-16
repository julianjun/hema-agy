---
id: pattern.motion-causality
title: 从单帧高分追到伪时序
kind: pattern
tags: [视频, 追溯影响]
applies_to: [video]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Is Space-Time Attention All You Need for Video Understanding?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/bertasius21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
视频模型优于静态模型。

## 最小做法
让静态模型看到同数量帧再池化，另测时间反转类别。

## 看什么信号
两者相当时收益可能仅来自多视图。
