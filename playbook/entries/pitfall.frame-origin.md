---
id: pitfall.frame-origin
title: 坐标原点泄露场景
kind: pitfall
tags: [三维与点云, 常见误判]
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
场景在固定位置采集。

## 最小做法
对每个对象中心化并保留相对结构，配仅坐标中心分类器。

## 看什么信号
业务需要绝对定位时不能简单视为捷径。
