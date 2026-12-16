---
id: lens.effective-shot
title: 标注张数等于多样性吗
kind: lens
tags: [小样本迁移, 规模与数据量]
applies_to: [fewshot]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Task Discrepancy Maximization for Fine-Grained Few-Shot Classification
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Task_Discrepancy_Maximization_for_Fine-Grained_Few-Shot_Classification_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 规模与数据量
---

## 什么时候用
每个对象有多视图。

## 最小做法
同样四张，对照一对象四视图和四对象单视图。

## 看什么信号
只随对象数增益时按独立对象计预算。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
