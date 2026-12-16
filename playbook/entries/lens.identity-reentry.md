---
id: lens.identity-reentry
title: 短暂消失后谁丢失身份
kind: lens
tags: [视频, 检测, 错误结构]
applies_to: [video, detection]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Opening Up Open World Tracking
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Liu_Opening_Up_Open_World_Tracking_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 错误结构
---

## 什么时候用
目标反复进出视野。

## 最小做法
对齐重现帧，比较可见前后身份切换与同长连续片段。

## 看什么信号
只有重现时恶化指向关联。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
