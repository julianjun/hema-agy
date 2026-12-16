---
id: lens.point-edge-fail
title: 错误集中在物体交界吗
kind: lens
tags: [三维与点云, 分割, 错误结构]
applies_to: [pointcloud, segmentation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Attention-Based Point Cloud Edge Sampling
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Wu_Attention-Based_Point_Cloud_Edge_Sampling_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 错误结构
---

## 什么时候用
有逐点标签。

## 最小做法
按局部异类比例分箱，控制邻域点数和距离。

## 看什么信号
同密度内部点也恶化时先查稀疏性。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
