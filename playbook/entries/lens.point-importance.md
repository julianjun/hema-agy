---
id: lens.point-importance
title: 关键点只是稀疏点吗
kind: lens
tags: [三维与点云, 可解释性, 特征归因与反事实]
applies_to: [pointcloud, explain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Attention-Based Point Cloud Edge Sampling
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Wu_Attention-Based_Point_Cloud_Edge_Sampling_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
解释以点权重呈现。

## 最小做法
从同密度和曲率区间抽随机点，跟高权重点做等数移除。

## 看什么信号
匹配后效果消失说明权重在追踪几何分布。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
