---
id: pitfall.future-frames
title: 在线结果看到了未来
kind: pitfall
tags: [视频, 常见误判]
applies_to: [video]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Opening Up Open World Tracking
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Liu_Opening_Up_Open_World_Tracking_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
时序模块支持双向上下文。

## 最小做法
同一时刻比较完整序列与前缀单独推理。

## 看什么信号
前缀不一致时说明在线声明需限制。
