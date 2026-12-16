---
id: tool.layer-neighbor
title: 邻域存活曲线
kind: tool
tags: [自监督与基础模型, 检索与度量, 分析工具]
applies_to: [representation, retrieval]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Label-Free Explainability for Unsupervised Models
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/crabbe22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
需要追踪表示变化。

## 最小做法
固定参考样本，逐层计算前十邻居集合交并比。

## 看什么信号
突变后任务召回不变提示冗余重排。
