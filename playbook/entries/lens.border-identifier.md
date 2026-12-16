---
id: lens.border-identifier
title: 边框能识别来源吗
kind: lens
tags: [分类, 域泛化, 捷径与混杂]
applies_to: [classification, domain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Leakage Detection and De-duplication in Large Scale Geospatial Image Datasets
  year: 2026
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2026/html/Adimoolam_Data_Leakage_Detection_and_De-duplication_in_Large_Scale_Geospatial_Image_CVPR_2026_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 捷径与混杂
---

## 什么时候用
多来源裁图格式不同。

## 最小做法
用边宽与填充色拟合小分类器，与去边后同类样本的来源预测对照。

## 看什么信号
可读但移除后任务不变时只记元数据关联。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
