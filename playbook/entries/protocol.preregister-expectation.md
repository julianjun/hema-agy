---
id: protocol.preregister-expectation
title: 跑前写预期：没有预期就没有意外
kind: protocol
tags: [preregistration, expectation, surprise]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: The preregistration revolution
  venue: PNAS
  year: 2018
  note: Nosek et al.
status: seed
scope: seed
---

## 什么时候用
每一个探索实验。

## 最小做法
1. 登记实验时写 `rh exp new --kind explore --expect "…"`：预计看到什么、数值大概多少。
2. 跑完逐条对照：符合预期的写一句即可，偏离预期的写成发现（`rh finding new`）。

## 看什么信号
- 偏差越大、越能复现，越值得研究员关注。

## 常见误读
- 事后补写的预期不可信，系统会标注。

## 相关条目
protocol.exploration-round
