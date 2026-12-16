---
id: fix.smooth-baseline
title: 小幅标签平滑对照
kind: fix
tags: [标签噪声, 简单对照]
applies_to: [noise]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: To Smooth or Not? When Label Smoothing Meets Noisy Labels
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/wei22b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
错标疑虑但无额外真值。

## 最小做法
只在训练标签试预定平滑量，固定步数，与无平滑头比较。

## 看什么信号
若只改置信度而排序不动则不宣称纠错。
