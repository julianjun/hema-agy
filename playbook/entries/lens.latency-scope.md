---
id: lens.latency-scope
title: 低比特省下了多少实际时间
kind: lens
tags: [压缩, 评测口径]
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
family: 评测口径
---

## 什么时候用
部署开销偏高。

## 最小做法
固定硬件与批量，分开计核心计算、转换及端到端尾延迟。

## 看什么信号
只有算子变快时不宣称端到端加速。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
