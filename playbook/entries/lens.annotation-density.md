---
id: lens.annotation-density
title: 稀疏点是否避开边缘
kind: lens
tags: [分割, 标签噪声, 标注协议与分歧]
applies_to: [segmentation, noise]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Pointly-Supervised Instance Segmentation
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Cheng_Pointly-Supervised_Instance_Segmentation_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
只有点监督或点评估。

## 最小做法
在小批全标图上模拟同数量均匀点与中心点，比较估计偏差。

## 看什么信号
中心点过于乐观时不能外推轮廓。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
