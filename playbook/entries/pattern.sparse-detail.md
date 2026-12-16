---
id: pattern.sparse-detail
title: 从小部件消失追到采样
kind: pattern
tags: [三维与点云, 追溯影响]
applies_to: [pointcloud]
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
细部召回随深度骤降。

## 最小做法
逐级跟踪部件保留点和最后一次可分层，对照同尺度主体。

## 看什么信号
点仍在但标签丢失时查聚合。
