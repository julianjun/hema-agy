---
id: lens.attribute-binding
title: 属性属于哪个对象
kind: lens
tags: [多模态, 可解释性, 特征归因与反事实]
applies_to: [multimodal, explain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Quantifying Societal Bias Amplification in Image Captioning
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Hirota_Quantifying_Societal_Bias_Amplification_in_Image_Captioning_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
多对象图像附有描述。

## 最小做法
交换两个对象的属性词，保持词频和长度，比较匹配分差。

## 看什么信号
两句等分可能只识别词袋。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
