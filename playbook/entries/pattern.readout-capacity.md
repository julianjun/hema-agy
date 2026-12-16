---
id: pattern.readout-capacity
title: 从强微调追到弱读出
kind: pattern
tags: [自监督与基础模型, 小样本迁移, 追溯影响]
applies_to: [representation, fewshot]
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
只有复杂头能读出某属性。

## 最小做法
等标签预算比较最近中心、线性与小非线性头，配随机表示。

## 看什么信号
随机表示也提升提示读出器在记忆。
