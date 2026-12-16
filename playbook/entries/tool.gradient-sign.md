---
id: tool.gradient-sign
title: 按层对齐更新方向
kind: tool
tags: [标签噪声, 压缩, 外域诊断]
applies_to: [noise, compression]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Asymmetric Loss Functions for Learning with Noisy Labels
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/zhou21f.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
比较低精度或稳健损失。

## 最小做法
对同一批次列梯度方向一致率和范数比，剔除双零项。

## 看什么信号
高一致率可能掩盖少量高幅反向更新。
