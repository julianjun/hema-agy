---
id: lens.quantization-step
title: 精度损失何时出现
kind: lens
tags: [压缩, 训练动态]
applies_to: [compression]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "HAWQ-V3: Dyadic Neural Network Quantization"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/yao21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 训练动态
---

## 什么时候用
有逐层低精度开关。

## 最小做法
从高精度逐块替换并逆向恢复，比较首个输出突变。

## 看什么信号
只有多块联用时崩溃提示交互。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
