---
id: tool.signed-distance
title: 有符号边界距离
kind: tool
tags: [分割, 分析工具]
applies_to: [segmentation]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Segment Anything
  year: 2023
  venue: ICCV
  url: "https://openaccess.thecvf.com/content/ICCV2023/html/Kirillov_Segment_Anything_ICCV_2023_paper.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
物体轮廓系统性偏大。

## 最小做法
用真值内外定义正负号，汇总预测轮廓到真值的分位数。

## 看什么信号
正负尾部都大时平均偏移会互相抵消。
