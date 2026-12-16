---
id: fix.explanation-depth
title: 限制解释规则复杂度
kind: fix
tags: [可解释性, 简单对照]
applies_to: [explain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: On the price of explainability for some clustering problems
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/laber21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
解释树过深。

## 最小做法
按开发保真损失容忍度选择最浅树，与等深随机树对照。

## 看什么信号
未见组损失突增说明规则记忆。
