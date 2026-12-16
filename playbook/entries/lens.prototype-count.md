---
id: lens.prototype-count
title: 一个类别需要几个中心
kind: lens
tags: [分割, 自监督与基础模型, 表征几何]
applies_to: [segmentation, representation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Rethinking Semantic Segmentation: A Prototype View"
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Zhou_Rethinking_Semantic_Segmentation_A_Prototype_View_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 表征几何
---

## 什么时候用
同类外观有多个模式。

## 最小做法
冻结像素特征，用训练区每类一到四个中心在独立图像比较召回。

## 看什么信号
只在训练图变好提示记忆。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
