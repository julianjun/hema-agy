---
id: lens.unseen-overlap
title: 未知类有没有被当背景
kind: lens
tags: [检测, 标签噪声, 数据与标签]
applies_to: [detection, noise]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Open-Set Semi-Supervised Object Detection
  year: 2022
  venue: ECCV
  url: "https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/617_ECCV_2022_paper.php"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 数据与标签
---

## 什么时候用
类别词表不完整。

## 最小做法
在随机负块与高分负块盲查词表外目标，分别计漏标。

## 看什么信号
仅高分块多时不能估全库污染率。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
