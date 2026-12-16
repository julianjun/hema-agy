---
id: tool.shot-jackknife
title: 支持集留一敏感度
kind: tool
tags: [小样本迁移, 分析工具]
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
每类至少两个支持样本。

## 最小做法
逐个删支持样本，记录查询概率差与翻转个数。

## 看什么信号
同一支持点跨任务持续主导值得复核。
