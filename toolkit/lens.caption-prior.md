---
id: lens.caption-prior
title: 只给句首能猜中属性吗
kind: lens
tags: [多模态, 生成, 捷径与混杂]
applies_to: [multimodal, generation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Quantifying Societal Bias Amplification in Image Captioning
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Hirota_Quantifying_Societal_Bias_Amplification_in_Image_Captioning_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 捷径与混杂
---

## 什么时候用
描述生成出现群体差异。

## 最小做法
相同前缀分别配真实图和随机匹配图，比较属性出现比例。

## 看什么信号
换图无变化提示语言先验，需排除标注缺失。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
