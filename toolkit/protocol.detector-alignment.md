---
id: protocol.detector-alignment
title: 统一候选与匹配预算
kind: protocol
tags: [检测, 可信比较]
applies_to: [detection]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: What Makes for End-to-End Object Detection?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/sun21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
比较两个检测系统。

## 最小做法
锁相同输入策略、每图候选上限和评价器，另保留官方设置。

## 看什么信号
优势只在某预算成立时注明范围。
