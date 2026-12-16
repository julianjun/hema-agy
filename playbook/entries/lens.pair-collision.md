---
id: lens.pair-collision
title: 一个描述对应几幅正确图
kind: lens
tags: [多模态, 检索与度量, 数据与标签]
applies_to: [multimodal, retrieval]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Uncurated Image-Text Datasets: Shedding Light on Demographic Bias"
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Garcia_Uncurated_Image-Text_Datasets_Shedding_Light_on_Demographic_Bias_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 数据与标签
---

## 什么时候用
图文检索存在重复语义。

## 最小做法
抽审同文异图的前排负例，重算多正例召回。

## 看什么信号
提升集中于通用描述时先查标注覆盖。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
