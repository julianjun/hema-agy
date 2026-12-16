---
id: lens.box-policy
title: 框紧松改变了谁的分数
kind: lens
tags: [检测, 标签噪声, 标注协议与分歧]
applies_to: [detection, noise]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: What Makes for End-to-End Object Detection?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/sun21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
不同来源有不同画框惯例。

## 最小做法
抽取同一对象双标框，固定检测结果重算匹配。

## 看什么信号
得分随标法大幅变化先报告协议差。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
