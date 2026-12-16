---
id: protocol.click-budget
title: 匹配提示信息量
kind: protocol
tags: [分割, 可信比较]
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
比较交互式分割器。

## 最小做法
固定首点和追加点击策略，按每次点击报告增益。

## 看什么信号
真值最佳掩膜选择仅作上界。
