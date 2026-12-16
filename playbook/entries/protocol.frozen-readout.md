---
id: protocol.frozen-readout
title: 统一表示读出预算
kind: protocol
tags: [自监督与基础模型, 可信比较]
applies_to: [representation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Masked Autoencoders Are Scalable Vision Learners
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/He_Masked_Autoencoders_Are_Scalable_Vision_Learners_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
骨干维度不同。

## 最小做法
同一训练组与验证预算下分别报告原生维度和训练集拟合的等维投影。

## 看什么信号
只在原生维度领先时保留容量解释。
