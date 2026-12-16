---
id: protocol.rigid-consistency
title: 刚体变换一致性
kind: protocol
tags: [三维与点云, 可信比较]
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
有方向或三维框输出。

## 最小做法
旋转点集后把预测逆变换回原空间，再按对象匹配。

## 看什么信号
分类要求不变，方向量应随坐标变换。
