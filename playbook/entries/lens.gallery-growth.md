---
id: lens.gallery-growth
title: 图库扩大时何处退化
kind: lens
tags: [检索与度量, 规模与数据量]
applies_to: [retrieval]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Correlation Verification for Image Retrieval
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Correlation_Verification_for_Image_Retrieval_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 规模与数据量
---

## 什么时候用
检索上线规模更大。

## 最小做法
保留正例，逐级增加异类干扰项，区分相似与随机干扰。

## 看什么信号
只怕相似项时需报告候选构成。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
