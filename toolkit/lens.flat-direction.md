---
id: lens.flat-direction
title: 局部敏感性是否集中于少数方向
kind: lens
tags: [自监督与基础模型, 优化与损失曲面]
applies_to: [representation]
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
有冻结检查点。

## 最小做法
按层范数匹配随机方向与开发梯度方向，两侧等距测损失。

## 看什么信号
只有梯度方向昂起时不能称各向尖锐。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
