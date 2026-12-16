---
id: lens.index-approximation
title: 近似索引损失在哪里
kind: lens
tags: [检索与度量, 压缩, 推理与决策]
applies_to: [retrieval, compression]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Correlation Verification for Image Retrieval
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Correlation_Verification_for_Image_Retrieval_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
压缩图库后召回下降。

## 最小做法
同一嵌入在小图库穷举对照实际索引，分距离间隔算漏检。

## 看什么信号
穷举也漏时要回到表征。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
