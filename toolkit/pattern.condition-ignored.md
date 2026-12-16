---
id: pattern.condition-ignored
title: 从逼真样本追到条件失效
kind: pattern
tags: [生成, 追溯影响]
applies_to: [generation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: A Language for Counterfactual Generative Models
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/tavares21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
单看输出难辨输入作用。

## 最小做法
配对交换条件，盲选哪张对应原请求，加入真实配对校准难度。

## 看什么信号
连真实对也难辨时先修评价。
