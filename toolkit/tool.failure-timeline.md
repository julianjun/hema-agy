---
id: tool.failure-timeline
title: 对齐失败前后的时间轴
kind: tool
tags: [视频, 分析工具]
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
长序列偶发跟踪丢失。

## 最小做法
按首次丢失对齐遮挡、速度、目标面积，配同轨正常窗口。

## 看什么信号
只在事后变化的变量不能解释触发。
