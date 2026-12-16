---
id: fix.voxel-equal
title: 按空间网格均衡取点
kind: fix
tags: [三维与点云, 简单对照]
applies_to: [pointcloud]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Surface Representation for Point Clouds
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Ran_Surface_Representation_for_Point_Clouds_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
近端密集点占满预算。

## 最小做法
固定点数，对比每格优先保留一点与均匀抽样。

## 看什么信号
稀疏处噪点也可能被放大。
