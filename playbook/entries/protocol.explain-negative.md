---
id: protocol.explain-negative
title: 解释的负对照
kind: protocol
tags: [可解释性, 可信比较]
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
归因缺少独立真值。

## 最小做法
同一输入分别解释目标、随机输出和打乱权重的模型。

## 看什么信号
三者高度一致时不主张特定目标解释。
