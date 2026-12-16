---
id: tool.noncoverage-map
title: 覆盖缺口定位
kind: tool
tags: [域泛化, 长尾, 外域诊断]
applies_to: [domain, longtail]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Modular Conformal Calibration
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/marx22a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
总体覆盖达到目标。

## 最小做法
分组列未覆盖数量和集合宽度，按独立留出组复核。

## 看什么信号
反复找最差组会放大偶然偏差。
