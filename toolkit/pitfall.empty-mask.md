---
id: pitfall.empty-mask
title: 空图约定左右结论
kind: pitfall
tags: [分割, 常见误判]
applies_to: [segmentation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Segment Anything
  year: 2023
  venue: ICCV
  url: "https://openaccess.thecvf.com/content/ICCV2023/html/Kirillov_Segment_Anything_ICCV_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
背景图占比高。

## 最小做法
单列空图误报和非空图重叠率，再比较空空计一与排除。

## 看什么信号
方法排名依赖约定时同时公布。
