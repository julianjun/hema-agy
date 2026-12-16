---
id: lens.background-shortcut
title: 前景/背景拆分：只给背景，模型还能猜对吗
kind: lens
family: 捷径与混杂
tags: [shortcut, background, counterfactual]
applies_to: [classification, detection, representation]
cost: 小时级（需要前景掩码或框）
sources:
- title: "Noise or Signal: The Role of Image Backgrounds in Object Recognition"
  venue: ICLR
  year: 2021
- title: Recognition in Terra Incognita
  venue: ECCV
  year: 2018
status: seed
scope: seed
---

## 什么时候用
目标只占图像一小部分；不同类别往往在不同环境下采集；怀疑模型看错了地方。

## 最小做法
1. 构造变体：只留前景（背景置灰）、只留背景（前景置灰）、前景贴到别的类别的背景上。
2. 对每个变体测准确率。
3. 统计“换背景后预测跟着背景走”的比例。

## 看什么信号
- 只给背景准确率远高于随机：背景是捷径。
- 换背景后预测跟着背景走：模型依赖背景而非目标。

## 常见误读
- 置灰本身是分布外输入，准确率下降一部分来自伪影。用多种遮挡方式对照。

## 相关条目
lens.site-signature、lens.texture-shape-conflict
