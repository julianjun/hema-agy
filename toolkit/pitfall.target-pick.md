---
id: pitfall.target-pick
title: 用目标域挑了最有利的轮次
kind: pitfall
tags: [域泛化, 常见误判]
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
论文只报最佳外域。

## 最小做法
用已有曲线比较源端选点和事后外域上限，单列区别。

## 看什么信号
只有上限占优不支持可部署性。
