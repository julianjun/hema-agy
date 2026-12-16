---
id: lens.point-permute
title: 点集排列不变性
kind: lens
tags: [三维与点云, 不变性与扰动]
applies_to: [pointcloud]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Surface Representation for Point Clouds
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Ran_Surface_Representation_for_Point_Clouds_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 不变性与扰动
---

## 什么时候用
模型声称只用几何结构。

## 最小做法
冻结采样中心和随机数，置换输入后逆置换逐点输出。

## 看什么信号
仅重选中心时变动指向采样实现。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
