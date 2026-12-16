---
id: lens.edge-bend
title: 局部曲面是否保真
kind: lens
tags: [三维与点云, 自监督与基础模型, 表征几何]
applies_to: [pointcloud, representation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Surface Representation for Point Clouds
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Ran_Surface_Representation_for_Point_Clouds_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 表征几何
---

## 什么时候用
点集有法向或曲率估计。

## 最小做法
按曲率分位比较特征近邻与曲面近邻交集，匹配点密度。

## 看什么信号
密度匹配后差异消失说明采样混杂。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
