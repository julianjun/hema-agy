---
id: fix.fixed-noise
title: 固定非关键层噪声
kind: fix
tags: [生成, 简单对照]
applies_to: [generation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Understanding Noise Injection in GANs
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/feng21g.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
相同条件输出细节跳动。

## 最小做法
固定一层噪声，其他随机源不变，检查一致性与多样性。

## 看什么信号
一致但覆盖受损标为副作用。
