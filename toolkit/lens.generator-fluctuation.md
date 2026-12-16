---
id: lens.generator-fluctuation
title: 不同快照在丢失哪些模式
kind: lens
tags: [生成, 训练动态]
applies_to: [generation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Understanding Noise Injection in GANs
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/feng21g.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 训练动态
---

## 什么时候用
有固定噪声输入。

## 最小做法
同组噪声跨快照生成，跟踪覆盖簇与重复率。

## 看什么信号
质量均值上涨但覆盖持续收窄应分别报告。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
