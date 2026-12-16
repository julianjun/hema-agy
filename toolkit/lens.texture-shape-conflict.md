---
id: lens.texture-shape-conflict
title: 线索冲突：纹理和形状说法不一致时，模型信谁
kind: lens
family: 捷径与混杂
tags: [texture bias, shape, cue conflict, style transfer]
applies_to: [classification, representation]
cost: 小时级
sources:
- title: ImageNet-trained CNNs are biased towards texture; increasing shape bias improves accuracy and robustness
  venue: ICLR
  year: 2019
status: seed
scope: seed
---

## 什么时候用
怀疑模型依赖颜色、纹理、染色、成像风格等表层线索，而任务真正需要形状或结构。

## 最小做法
1. 构造线索冲突样本：A 类的形状 + B 类的纹理/颜色（风格迁移、颜色互换、纹理贴图）。
2. 统计模型按形状还是按纹理判断的比例。
3. 对比多个 baseline 和人类（如有）。

## 看什么信号
- 纹理偏好高且与跨来源掉点相关：可以写成“模型依赖了不该依赖的线索”。

## 常见误读
- 某些任务里纹理就是正确线索，不能一概视为偏差。要结合任务定义说清“应该”看什么。

## 相关条目
lens.background-shortcut、fix.augmentation-battery
