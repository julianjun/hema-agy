---
id: protocol.device-warmup
title: 设备实测计时
kind: protocol
tags: [压缩, 可信比较]
applies_to: [compression]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "HAWQ-V3: Dyadic Neural Network Quantization"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/yao21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
异步设备上比较延迟。

## 最小做法
固定批量与负载，预热后同步计时，另报冷启动和尾延迟。

## 看什么信号
样本少时不要强调高百分位。
