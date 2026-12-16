---
id: lens.open-set-score
title: 未知物体会被自信误认吗
kind: lens
tags: [检测, 校准与不确定性]
applies_to: [detection]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Open-Set Semi-Supervised Object Detection
  year: 2022
  venue: ECCV
  url: "https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/617_ECCV_2022_paper.php"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 校准与不确定性
---

## 什么时候用
存在开放类目标。

## 最小做法
单列未知框与纯背景，匹配面积后比较已知类最高分。

## 看什么信号
仅背景误报上升时先查密集背景。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
