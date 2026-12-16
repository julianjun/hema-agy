---
id: protocol.audit-blind
title: 盲查标注冲突
kind: protocol
tags: [标签噪声, 可信比较]
applies_to: [noise]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "Understanding Instance-Level Label Noise: Disparate Impacts and Treatments"
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/liu21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
需要人工复核。

## 最小做法
先隐去模型结果独立重标，再出示争议项并保留未决选项。

## 看什么信号
二次一致可能受提示影响，首次结果另报。
