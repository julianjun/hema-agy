---
id: pitfall.transductive-centering
title: 归一化借用了查询批
kind: pitfall
tags: [小样本迁移, 常见误判]
applies_to: [fewshot]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Task Discrepancy Maximization for Fine-Grained Few-Shot Classification
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Task_Discrepancy_Maximization_for_Fine-Grained_Few-Shot_Classification_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
要求单查询在线推理。

## 最小做法
固定支持集，将查询分别独立与整批标准化。

## 看什么信号
整批才好时属于可访问查询分布的设定。
