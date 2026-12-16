---
id: tool.modality-matrix
title: 图文交叉检索矩阵
kind: tool
tags: [多模态, 分析工具]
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
多模态结果不对称。

## 最小做法
固定正例关系，分别报双向前列命中和单例多例构成。

## 看什么信号
去掉重复描述后反转指向标注基数。
