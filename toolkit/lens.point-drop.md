---
id: lens.point-drop
title: 删点对细部是否不公平
kind: lens
tags: [三维与点云, 增强副作用]
applies_to: [pointcloud]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Attention-Based Point Cloud Edge Sampling
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Wu_Attention-Based_Point_Cloud_Edge_Sampling_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
对点云施加随机稀疏。

## 最小做法
比较全局随机、局部缺失和原始稀疏扫描的部件保留率。

## 看什么信号
合成缺失与实扫排序相反时限制结论。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
