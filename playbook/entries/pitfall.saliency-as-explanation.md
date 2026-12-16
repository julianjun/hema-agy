---
id: pitfall.saliency-as-explanation
title: 把归因图当成解释
kind: pitfall
tags: [saliency, explanation, attribution]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Sanity Checks for Saliency Maps
  venue: NeurIPS
  year: 2018
status: seed
scope: seed
---

## 什么时候用
用热力图证明“模型关注了正确区域”。

## 最小做法
1. 先做方法自检。
2. 用遮挡或干预实验验证：遮掉高亮区域，预测是否真的改变。

## 看什么信号
- 遮挡实验与归因一致：才可作为证据。

## 常见误读
- 好看的热力图不是证据。

## 相关条目
tool.saliency-sanity
