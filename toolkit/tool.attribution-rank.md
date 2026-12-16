---
id: tool.attribution-rank
title: 归因排名稳定区间
kind: tool
tags: [可解释性, 分析工具]
applies_to: [explain]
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
同图解释每次变化。

## 最小做法
重复解释并对等义变换逆映射，比较显著区域排名交集。

## 看什么信号
稳定但与随机网络相同不代表机制。
