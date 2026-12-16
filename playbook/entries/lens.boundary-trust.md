---
id: lens.boundary-trust
title: 边界的不确定性可靠吗
kind: lens
tags: [分割, 校准与不确定性]
applies_to: [segmentation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Segment Anything
  year: 2023
  venue: ICCV
  url: "https://openaccess.thecvf.com/content/ICCV2023/html/Kirillov_Segment_Anything_ICCV_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 校准与不确定性
---

## 什么时候用
区域总体准确率高。

## 最小做法
按距真值轮廓的距离比较预测熵与真实出错率。

## 看什么信号
边界带内高错低熵揭示盲区，核对标注偏差。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
