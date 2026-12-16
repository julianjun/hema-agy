---
id: lens.acquisition-protocol
title: 采集协议指纹：设备厂商、成像参数、医院流程是否被模型读出
kind: lens
family: 捷径与混杂
tags: [scanner, protocol, hospital, site]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟级
sources:
- title: Variable generalization performance of a deep learning model to detect pneumonia in chest radiographs
  venue: PLOS Medicine
  year: 2018
status: seed
scope: seed
---

## 什么时候用
多中心医学影像。

## 最小做法
1. 用 DICOM 或元数据列出设备与参数。
2. 按 lens.site-signature 的做法探针预测设备与医院。

## 看什么信号
- 设备或医院可被预测且与标签相关：存在捷径风险。

## 常见误读
- 元数据缺失时用图像统计量近似，结论要保守。

## 相关条目
lens.site-signature
