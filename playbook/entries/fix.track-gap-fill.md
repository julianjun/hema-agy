---
id: fix.track-gap-fill
title: 只补短时断轨
kind: fix
tags: [视频, 简单对照]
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
轨迹有内部空洞。

## 最小做法
按预设最大间隔线性补齐，仅用于离线可用未来帧的设定。

## 看什么信号
交叉运动时身份误接要计入代价。
