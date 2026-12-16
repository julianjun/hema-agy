---
id: tool.residual-neighborhood
title: 局部残差扫描
kind: tool
tags: [自监督与基础模型, 标签噪声, 外域诊断]
applies_to: [representation, noise]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: Out-of-Distribution Detection with Deep Nearest Neighbors
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/sun22d.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
错误散布难以命名。

## 最小做法
开发集建邻域，按局部错误超额锁定几个区域，用独立样本再分配。

## 看什么信号
第二批不富集时不能命名稳定错误簇。
