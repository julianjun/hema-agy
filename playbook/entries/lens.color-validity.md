---
id: lens.color-validity
title: 颜色扰动跨过类别边界吗
kind: lens
tags: [分类, 长尾, 增强副作用]
applies_to: [classification, longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Data Augmentation as Feature Manipulation
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/shen22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
颜色是部分标签的定义。

## 最小做法
按扰动量盲审原图对，比较依赖颜色和无关类别。

## 看什么信号
语义变动率先于模型错误上升时不可当稳健性。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
