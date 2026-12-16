---
id: lens.pixel-vs-instance
title: 大物体是否支配评价
kind: lens
tags: [分割, 评测口径]
applies_to: [segmentation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Pointly-Supervised Instance Segmentation
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Cheng_Pointly-Supervised_Instance_Segmentation_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 评测口径
---

## 什么时候用
实例大小悬殊。

## 最小做法
在同一预测上比像素汇总与实例等权，另列空图。

## 看什么信号
交叉排序时说明服务对象。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
