---
id: lens.threshold-plateau
title: 阈值附近有稳定区间吗
kind: lens
tags: [分类, 长尾, 推理与决策]
applies_to: [classification, longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
开发集最优阈值很尖。

## 最小做法
仅在开发集按组重抽，画效用与阈值曲线及最优位置分布。

## 看什么信号
极小移动就反转时避免报告单一峰值。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
