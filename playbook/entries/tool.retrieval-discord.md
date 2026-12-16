---
id: tool.retrieval-discord
title: 排序分歧清单
kind: tool
tags: [检索与度量, 多模态, 外域诊断]
applies_to: [retrieval, multimodal]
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
两个检索器总体持平。

## 最小做法
按各自独有的前列命中构成四格表，盲查语义重复。

## 看什么信号
互补集中于重复项时不主张方法互补。
