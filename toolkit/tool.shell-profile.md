---
id: tool.shell-profile
title: 按距离球壳统计局部结构
kind: tool
tags: [三维与点云, 分析工具]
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
点间距跨区域变化。

## 最小做法
按物理半径累积邻居和法向离散度，附多半径曲线。

## 看什么信号
仅最小半径波动大提示尺度不适配。
