---
id: pitfall.frozen-state
title: 冻结权重仍在写统计
kind: pitfall
tags: [自监督与基础模型, 域泛化, 常见误判]
applies_to: [representation, domain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Efficient Test-Time Model Adaptation without Forgetting
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/niu22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
推理对批大小敏感。

## 最小做法
比较前后缓冲区校验值，单样本与混合批读取相同样本。

## 看什么信号
统计变化时不能称为固定模型。
