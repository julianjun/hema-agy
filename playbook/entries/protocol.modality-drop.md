---
id: protocol.modality-drop
title: 公平缺模态评估
kind: protocol
tags: [多模态, 可信比较]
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
真实输入可能缺一部分。

## 最小做法
对固定样本分别模拟缺图、缺文和均完整，另报自然缺失群体。

## 看什么信号
人为丢失无法代表缺失机制。
