---
id: pitfall.language-only
title: 选项文本泄露答案
kind: pitfall
tags: [多模态, 语言模型, 常见误判]
applies_to: [multimodal, llm]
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
图文问答格式固定。

## 最小做法
在相同题集测试仅文字与打乱图片输入，按题型配对。

## 看什么信号
无图也能答对的题无法证明视觉理解。
