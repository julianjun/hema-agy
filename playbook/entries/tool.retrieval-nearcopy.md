---
id: tool.retrieval-nearcopy
title: 生成样本近复制核查
kind: tool
tags: [生成, 检索与度量, 外域诊断]
applies_to: [generation, retrieval]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Data Leakage Detection and De-duplication in Large Scale Geospatial Image Datasets
  year: 2026
  venue: CVPR
  url: "https://openaccess.thecvf.com/content/CVPR2026/html/Adimoolam_Data_Leakage_Detection_and_De-duplication_in_Large_Scale_Geospatial_Image_CVPR_2026_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
高相似结果疑似记忆。

## 最小做法
与允许检查的训练图库比近邻，再用独立真实样本的近邻分布作基准。

## 看什么信号
相似度极端才抽查，近邻本身不证明复制。
