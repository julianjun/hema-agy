---
id: lens.prompt-location
title: 点提示偏移几像素会怎样
kind: lens
tags: [分割, 不变性与扰动]
applies_to: [segmentation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Segment Anything
  year: 2023
  venue: ICCV
  url: "https://openaccess.thecvf.com/content/ICCV2023/html/Kirillov_Segment_Anything_ICCV_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 不变性与扰动
---

## 什么时候用
模型接受点击提示。

## 最小做法
同一物体从中心到边界等距采样提示，画重叠率曲线。

## 看什么信号
小目标单独看，越界提示不混入。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
