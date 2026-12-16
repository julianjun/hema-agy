---
id: tool.occlusion-duration
title: 失联时长分布
kind: tool
tags: [视频, 外域诊断]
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
只统计平均重现时间。

## 最小做法
记录失联起点、找回时刻和片段结束仍未找回的轨迹。

## 看什么信号
丢弃未找回者会低估恢复时间。
