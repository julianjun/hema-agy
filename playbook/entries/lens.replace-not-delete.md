---
id: lens.replace-not-delete
title: 移除显著区的效果来自填充值吗
kind: lens
tags: [可解释性, 分类, 特征归因与反事实]
applies_to: [explain, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Cartoon Explanations of Image Classifiers
  year: 2022
  venue: ECCV
  url: "https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/7464_ECCV_2022_paper.php"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
遮挡明显改变输出。

## 最小做法
等面积比较显著区和随机区，分别用模糊与匹配纹理填充。

## 看什么信号
排序随填充值反转时解释不稳。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
