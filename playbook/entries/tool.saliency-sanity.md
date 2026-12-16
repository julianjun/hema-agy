---
id: tool.saliency-sanity
title: 归因方法自检：随机化模型或标签后归因图还一样吗
kind: tool
tags: [saliency, sanity check, explanation]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟级
sources:
- title: Sanity Checks for Saliency Maps
  venue: NeurIPS
  year: 2018
status: seed
scope: seed
---

## 什么时候用
任何要用归因图下结论之前。

## 最小做法
1. 逐层随机化模型参数，看归因图是否随之改变。
2. 用随机标签训练的模型做对照。

## 看什么信号
- 归因图在随机化后几乎不变：该方法不能用来解释模型。

## 常见误读
- 通过自检也只说明方法不是完全无关，不代表解释正确。

## 相关条目
pitfall.saliency-as-explanation
