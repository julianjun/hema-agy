---
id: tool.reciprocal-gallery
title: 互为近邻率
kind: tool
tags: [检索与度量, 分析工具]
applies_to: [retrieval]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Correlation Verification for Image Retrieval
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Correlation_Verification_for_Image_Retrieval_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
存在大量非对称匹配。

## 最小做法
比较查询到图库与反向的前列交集，按身份频率归一。

## 看什么信号
一对多任务下非互惠不必然错。
