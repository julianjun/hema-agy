---
id: lens.selection-inversion
title: 验证集偏爱的方案会反转吗
kind: lens
tags: [域泛化, 分布偏移与迁移]
applies_to: [domain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Failure Modes of Domain Generalization Algorithms
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Galstyan_Failure_Modes_of_Domain_Generalization_Algorithms_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 分布偏移与迁移
---

## 什么时候用
已有多域开发成绩。

## 最小做法
轮流藏起一域，用其余域排序，再算留域秩相关。

## 看什么信号
排序不稳时不能只报最优模型。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
