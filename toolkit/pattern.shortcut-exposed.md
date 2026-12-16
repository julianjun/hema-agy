---
id: pattern.shortcut-exposed
title: 证明模型走了捷径，再用最小改动逼它走正路
kind: pattern
tags: [motivation, shortcut, spurious]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: ImageNet-trained CNNs are biased towards texture; increasing shape bias improves accuracy and robustness
  venue: ICLR
  year: 2019
- title: Shortcut learning in deep neural networks
  venue: Nature Machine Intelligence
  year: 2020
status: seed
scope: seed
---

## 什么时候用
体检镜头（背景、纹理、来源）发现模型依赖了不该依赖的线索。

## 最小做法
1. 用线索冲突实验量化依赖程度。
2. 证明依赖程度与真实部署失败相关。
3. 设计只破坏捷径、不破坏真实信号的训练改动。

## 看什么信号
- 捷径依赖 → 部署失败的因果链条完整。

## 常见误读
- 证明“相关”还不够，要通过干预（去掉捷径）显示性能变化。

## 相关条目
lens.texture-shape-conflict、lens.site-signature
