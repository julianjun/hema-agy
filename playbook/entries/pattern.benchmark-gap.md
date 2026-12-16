---
id: pattern.benchmark-gap
title: 基准上的进步在真实条件下不成立
kind: pattern
tags: [motivation, benchmark, external validity]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Do ImageNet Classifiers Generalize to ImageNet?
  venue: ICML
  year: 2019
- title: Common pitfalls and recommendations for using machine learning to detect and prognosticate for COVID-19 using chest radiographs and CT scans
  venue: Nature Machine Intelligence
  year: 2021
status: seed
scope: seed
---

## 什么时候用
公开基准与真实采集条件差别很大；领域内大家只在少数公开集上比较。

## 最小做法
1. 按基准的采集流程重建一个新测试集，或收集真实部署条件下的数据。
2. 比较各方法在基准与新数据上的排名。
3. 分析差距来自哪里（采集条件、标注、类别分布）。

## 看什么信号
- 排名在新数据上大幅改变：基准不能代表真实场景。

## 常见误读
- 新测试集要说明采集方式，避免引入新的偏差。

## 相关条目
lens.leave-one-domain-out、lens.accuracy-on-the-line
