---
id: pitfall.intervention-shift
title: 遮挡图本身越界
kind: pitfall
tags: [可解释性, 常见误判]
applies_to: [explain]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Cartoon Explanations of Image Classifiers
  year: 2022
  venue: ECCV
  url: "https://www.ecva.net/papers/eccv_2022/papers_ECCV/html/7464_ECCV_2022_paper.php"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
删去区域后模型异常自信。

## 最小做法
用训练参考近邻检查干预前后距离并与自然遮挡对照。

## 看什么信号
远离分布的替换不能直接证明原始因果。
