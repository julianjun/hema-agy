---
id: lens.support-saturation
title: 少量标注补了多少缺口
kind: lens
tags: [小样本迁移, 域泛化, 分布偏移与迁移]
applies_to: [fewshot, domain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Task Discrepancy Maximization for Fine-Grained Few-Shot Classification
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Task_Discrepancy_Maximization_for_Fine-Grained_Few-Shot_Classification_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 分布偏移与迁移
---

## 什么时候用
可独立留出目标支持组。

## 最小做法
固定查询集，把支持数从零增至每类一、二、四组并重抽。

## 看什么信号
首组就追回差距时别把问题归为不可迁移。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
