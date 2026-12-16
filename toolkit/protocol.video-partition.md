---
id: protocol.video-partition
title: 按视频源隔离片段
kind: protocol
tags: [视频, 可信比较]
applies_to: [video]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Is Space-Time Attention All You Need for Video Understanding?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/bertasius21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
长视频被截成多个窗口。

## 最小做法
先按原始事件或拍摄者分组，再切片并查时间重叠。

## 看什么信号
无法追溯来源的片段不能证明独立。
