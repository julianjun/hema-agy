---
id: pattern.episode-outlier
title: 从平均失效追到特定支持样本
kind: pattern
tags: [小样本迁移, 追溯影响]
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
重抽任务波动很大。

## 最小做法
固定查询逐一替换支持样本，按独立任务核对影响。

## 看什么信号
单个异常标注驱动时先澄清数据。
