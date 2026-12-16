---
id: lens.noise-direction
title: 随机扰动增强了什么
kind: lens
tags: [生成, 优化与损失曲面]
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
family: 优化与损失曲面
---

## 什么时候用
生成器带噪声输入。

## 最小做法
固定条件与潜码，单独重采不同层噪声，比细节和语义变动。

## 看什么信号
语义也跳变时噪声不只补细节。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
