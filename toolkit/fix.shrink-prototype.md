---
id: fix.shrink-prototype
title: 向训练总体中心收缩
kind: fix
tags: [小样本迁移, 简单对照]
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
单个支持点噪声强。

## 最小做法
仅在训练任务选择收缩量，独立情景比较原型与收缩原型。

## 看什么信号
类间间隔同步缩小时查混淆。
