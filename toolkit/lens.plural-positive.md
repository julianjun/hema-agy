---
id: lens.plural-positive
title: 图库漏标多少正例
kind: lens
tags: [检索与度量, 标签噪声, 标注协议与分歧]
applies_to: [retrieval, noise]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Correlation Verification for Image Retrieval
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Correlation_Verification_for_Image_Retrieval_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
同一对象有多个合理候选。

## 最小做法
对两方法各自独有的前排结果盲审，等量抽尾部作参照。

## 看什么信号
只审某模型候选会偏向该模型。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
