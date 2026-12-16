---
id: protocol.paired-latent
title: 配对随机生成
kind: protocol
tags: [生成, 可信比较]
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
比较同一生成器的局部修改。

## 最小做法
按条件与随机种子配对，随机化展示顺序并按条件聚合。

## 看什么信号
同一条件的许多样本不算多个独立任务。
