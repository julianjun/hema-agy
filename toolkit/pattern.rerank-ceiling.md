---
id: pattern.rerank-ceiling
title: 从排序收益追到召回上限
kind: pattern
tags: [检索与度量, 追溯影响]
applies_to: [retrieval]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Correlation Verification for Image Retrieval
  year: 2022
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2022/html/Lee_Correlation_Verification_for_Image_Retrieval_CVPR_2022_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
重排分数止步。

## 最小做法
计算前若干候选内存在正例的比例和理想排序上限。

## 看什么信号
正例根本未入围时再排无用。
