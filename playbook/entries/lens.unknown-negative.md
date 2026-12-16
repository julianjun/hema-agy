---
id: lens.unknown-negative
title: 缺标是否等同负例
kind: lens
tags: [检测, 长尾, 标注协议与分歧]
applies_to: [detection, longtail]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Open-Set Semi-Supervised Object Detection
  year: 2022
  venue: ECCV
  url: "https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/617_ECCV_2022_paper.php"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
来源只标部分目标。

## 最小做法
在全标交集内重算误报并对照未知区域忽略的结果。

## 看什么信号
忽略后改善也可能来自过滤困难区。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
