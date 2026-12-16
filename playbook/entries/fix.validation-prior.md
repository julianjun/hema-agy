---
id: fix.validation-prior
title: 固定先验校正
kind: fix
tags: [分类, 长尾, 简单对照]
applies_to: [classification, longtail]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
部署先验有独立来源。

## 最小做法
只用训练与开发先验平移类别对数分数，与原头同一阈值比较。

## 看什么信号
条件分布变化时校正可能增加误报。
