---
id: tool.resolution-skin
title: 细部尺度相对采样间距
kind: tool
tags: [三维与点云, 分割, 外域诊断]
applies_to: [pointcloud, segmentation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Attention-Based Point Cloud Edge Sampling
  year: 2023
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2023/html/Wu_Attention-Based_Point_Cloud_Edge_Sampling_CVPR_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
小物体局部点不足。

## 最小做法
按最窄部位宽度与邻点距离之比分箱报告召回。

## 看什么信号
换绝对大小后排序变化提示密度限制。
