---
id: lens.masked-target
title: 重建目标是不是太容易
kind: lens
tags: [自监督与基础模型, 生成, 数据与标签]
applies_to: [representation, generation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Masked Autoencoders Are Scalable Vision Learners
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/He_Masked_Autoencoders_Are_Scalable_Vision_Learners_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 数据与标签
---

## 什么时候用
遮挡建模重建误差很低。

## 最小做法
对同一遮挡用邻域均值与模型预测，分纹理密度看误差差。

## 看什么信号
只有平坦区低误差不代表语义学习。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
