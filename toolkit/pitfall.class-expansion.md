---
id: pitfall.class-expansion
title: 选项增加被误认为遗忘
kind: pitfall
tags: [持续学习, 常见误判]
applies_to: [continual]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Kernel Continual Learning
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/derakhshani21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
类别集合随阶段扩展。

## 最小做法
在历史类子表与全部类分别复算旧样本表现。

## 看什么信号
仅全类受损时检查新旧类竞争。
