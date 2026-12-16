---
id: protocol.query-family
title: 按查询实体成组比较
kind: protocol
tags: [检索与度量, 可信比较]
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
一个对象多张查询。

## 最小做法
锁定正例表和图库，用对象级配对重抽估计召回差。

## 看什么信号
同实体视图重复不增加独立置信度。
