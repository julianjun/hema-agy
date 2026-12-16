---
id: lens.mask-layout
title: 遮挡形状会改变难度吗
kind: lens
tags: [自监督与基础模型, 增强副作用]
applies_to: [representation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Masked Autoencoders Are Scalable Vision Learners
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/He_Masked_Autoencoders_Are_Scalable_Vision_Learners_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
重建使用随机掩膜。

## 最小做法
保持遮挡比例，比较连块与散点重建及下游读出。

## 看什么信号
重建变难但读出不变时不把两者等同。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
