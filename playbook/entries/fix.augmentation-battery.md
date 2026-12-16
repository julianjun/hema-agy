---
id: fix.augmentation-battery
title: 增强组合：颜色、几何、混合类增强
kind: fix
tags: [augmentation, mixup, cutmix, color jitter]
applies_to: [classification, segmentation, detection, representation]
cost: 每种一次训练
sources:
- title: "AutoAugment: Learning Augmentation Strategies From Data"
  venue: CVPR
  year: 2019
- title: "mixup: Beyond Empirical Risk Minimization"
  venue: ICLR
  year: 2018
- title: "CutMix: Regularization Strategy to Train Strong Classifiers with Localizable Features"
  venue: ICCV
  year: 2019
status: seed
scope: seed
---

## 什么时候用
任何与外观、采集条件、颜色、尺度相关的痛点。审稿人最先会问“加强增强不就好了”。

## 最小做法
1. 至少试三档：针对痛点的定向增强（如颜色抖动对应来源差异）、通用强增强、混合类增强。
2. 记录对整体指标和痛点子群指标的影响。

## 看什么信号
- 增强只恢复了一小部分，或以损失整体性能为代价：痛点第③条成立。

## 常见误读
- 增强强度要调过；只试一个弱设置就说“增强没用”站不住。

## 相关条目
protocol.naive-fix-battery
