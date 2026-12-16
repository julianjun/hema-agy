---
id: fix.pool-choice
title: 换读出池化
kind: fix
tags: [自监督与基础模型, 简单对照]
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
标记和局部向量均可取。

## 最小做法
冻结编码器，用相同训练索引读全局标记或有效位置均值。

## 看什么信号
差距随掩膜修正而消失说明填充污染。
