---
id: lens.single-cell-crop-context
title: 单细胞裁剪与上下文：裁剪框、邻近细胞和背景对表征有多大影响
kind: lens
family: 捷径与混杂
tags: [crop, context, background, neighboring cells]
applies_to: [representation, classification]
cost: 小时级
sources:
- title: "Noise or Signal: The Role of Image Backgrounds in Object Recognition"
  venue: ICLR
  year: 2021
status: seed
scope: seed
---

## 什么时候用
单细胞图像由检测或人工裁剪得到；不同数据集裁剪框大小、居中方式、背景（红细胞密度、血浆颜色）不同。

## 最小做法
1. 对同一细胞做多种裁剪（紧框、宽框、遮掉背景）。
2. 比较特征变化与预测变化。
3. 按数据集统计背景像素占比。

## 看什么信号
- 只改背景或裁剪就改变预测：表征依赖上下文，可能是来源捷径。

## 常见误读
- 部分形态判断确实需要上下文（与周围细胞比较大小），要结合领域资料区分。

## 相关条目
lens.background-shortcut
