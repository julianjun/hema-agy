---
id: fix.component-filter
title: 过滤孤立小区域
kind: fix
tags: [分割, 简单对照]
applies_to: [segmentation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "Rethinking Semantic Segmentation: A Prototype View"
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Zhou_Rethinking_Semantic_Segmentation_A_Prototype_View_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
噪点干扰面积统计。

## 最小做法
在开发集锁最小面积，分别报去掉噪点和误删真小物体。

## 看什么信号
误删影响超过收益就保留原版。
