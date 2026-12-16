---
id: pattern.plausibility-gap
title: 从好看的解释追到预测依赖
kind: pattern
tags: [可解释性, 追溯影响]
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
人工偏好与模型解释吻合。

## 最小做法
将盲评清晰度与区域替换后的输出变化分列。

## 看什么信号
易懂和忠实分离时不能混成总分。
