---
id: tool.counterexample-pairs
title: 匹配反例检索
kind: tool
tags: [域泛化, 可解释性, 外域诊断]
applies_to: [domain, explain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Domain Generalization using Causal Matching
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/mahajan21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
直觉认为某属性必然致错。

## 最小做法
匹配任务变量，检索属性存在却正确和属性缺失却错误的对照。

## 看什么信号
两类均出现时排除简单充分必要叙述。
