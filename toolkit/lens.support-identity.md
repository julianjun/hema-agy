---
id: lens.support-identity
title: 支持集与查询共享身份
kind: lens
tags: [小样本迁移, 检索与度量, 捷径与混杂]
applies_to: [fewshot, retrieval]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Augmentation for Meta-Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/ni21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 捷径与混杂
---

## 什么时候用
多个视角来自同一对象。

## 最小做法
等量抽取身份重合与独立的任务，控制类别与视角分布。

## 看什么信号
仅重合任务优势大提示身份捷径。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
