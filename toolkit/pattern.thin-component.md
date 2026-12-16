---
id: pattern.thin-component
title: 从高重叠追到结构断裂
kind: pattern
tags: [分割, 追溯影响]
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
细长结构决定连通性。

## 最小做法
按标注宽度分层计断点，与等面积边界偏移对照。

## 看什么信号
仅细处断裂且下游路径受阻才算重要。
