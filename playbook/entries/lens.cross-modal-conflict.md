---
id: lens.cross-modal-conflict
title: 图文冲突时听谁的
kind: lens
tags: [多模态, 错误结构]
applies_to: [multimodal]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Quantifying Societal Bias Amplification in Image Captioning
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Hirota_Quantifying_Societal_Bias_Amplification_in_Image_Captioning_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 错误结构
---

## 什么时候用
输入有独立可判定属性。

## 最小做法
交叉搭配相反属性文字和图片，检验两种单独输入。

## 看什么信号
单模态已无法答对时不能归因为融合。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
