---
id: fix.caption-templates
title: 平均等义模板
kind: fix
tags: [多模态, 简单对照]
applies_to: [multimodal]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "Uncurated Image-Text Datasets: Shedding Light on Demographic Bias"
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Garcia_Uncurated_Image-Text_Datasets_Shedding_Light_on_Demographic_Bias_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
单一措辞改变图文分类。

## 最小做法
开发集预先固定等义模板，按类平均归一化表示。

## 看什么信号
收益只出现在挑选过的模板时复验。
