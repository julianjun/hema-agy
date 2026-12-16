---
id: lens.frame-vs-track
title: 逐帧成功掩盖整段断轨吗
kind: lens
tags: [视频, 评测口径]
applies_to: [video]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Opening Up Open World Tracking
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Liu_Opening_Up_Open_World_Tracking_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 评测口径
---

## 什么时候用
有连续身份标注。

## 最小做法
比较帧等权、轨迹等权和完整不中断比例。

## 看什么信号
长轨迹支配均分时拆分长度。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
