---
id: pattern.caption-amplify
title: 从图文共现追到偏差放大
kind: pattern
tags: [多模态, 追溯影响]
applies_to: [multimodal]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Quantifying Societal Bias Amplification in Image Captioning
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Hirota_Quantifying_Societal_Bias_Amplification_in_Image_Captioning_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
生成描述出现刻板关联。

## 最小做法
在对象可见性一致时比较人工描述与生成描述的属性条件频率。

## 看什么信号
原标注也偏时需要独立参照。
