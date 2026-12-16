---
id: lens.uncertain-vs-wrong
title: 低置信是错标还是困难
kind: lens
tags: [标签噪声, 长尾, 数据与标签]
applies_to: [noise, longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Understanding Instance-Level Label Noise: Disparate Impacts and Treatments"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/liu21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 数据与标签
---

## 什么时候用
疑似错标得分与样本难度相关。

## 最小做法
从高低疑似组按类配对抽审，盲分错误、模糊与正确。

## 看什么信号
模糊居多时自动删样会丢掉困难例。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
