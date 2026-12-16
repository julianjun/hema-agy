---
id: pattern.domain-rescue
title: 从总体劣化追到获益子群
kind: pattern
tags: [域泛化, 追溯影响]
applies_to: [domain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Failure Modes of Domain Generalization Algorithms
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Galstyan_Failure_Modes_of_Domain_Generalization_Algorithms_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
域间差距大。

## 最小做法
同时保留提升与下降的匹配切片，换一个独立来源核查。

## 看什么信号
收益只在选中的域出现时收窄范围。
