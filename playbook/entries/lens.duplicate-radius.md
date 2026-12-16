---
id: lens.duplicate-radius
title: 近邻泄漏延伸多远
kind: lens
tags: [检索与度量, 域泛化, 数据与标签]
applies_to: [retrieval, domain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Leakage Detection and De-duplication in Large Scale Geospatial Image Datasets
  year: 2026
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2026/html/Adimoolam_Data_Leakage_Detection_and_De-duplication_in_Large_Scale_Geospatial_Image_CVPR_2026_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 数据与标签
---

## 什么时候用
样本具有时间或空间邻接。

## 最小做法
逐级扩大分组缓冲区，与等量随机删样对照。

## 看什么信号
仅按距离隔离时下降提示邻接依赖。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
