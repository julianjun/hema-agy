---
id: lens.vocabulary-collapse
title: 同义词合并是否吞掉区别
kind: lens
tags: [多模态, 语言模型, 标注协议与分歧]
applies_to: [multimodal, llm]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Uncurated Image-Text Datasets: Shedding Light on Demographic Bias"
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Garcia_Uncurated_Image-Text_Datasets_Shedding_Light_on_Demographic_Bias_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
不同标注体系共享描述词。

## 最小做法
对术语做一对一和多对一映射，抽审被合并的反义或程度词。

## 看什么信号
粗化后独有增益不能声称细粒度有效。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
