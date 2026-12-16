---
id: lens.scale-sharpness
title: 曲率比较是否依赖参数尺度
kind: lens
tags: [自监督与基础模型, 压缩, 优化与损失曲面]
applies_to: [representation, compression]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Sharp Minima Can Generalize For Deep Nets
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/dinh17b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 优化与损失曲面
---

## 什么时候用
两个网络参数范数差异大。

## 最小做法
对允许等价重参数化的相邻层作反向缩放，核输出不变后复测扰动损失。

## 看什么信号
函数未变而尖锐度换序则原比较失效。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
