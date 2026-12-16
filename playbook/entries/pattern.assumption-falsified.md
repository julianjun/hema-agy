---
id: pattern.assumption-falsified
title: 一个人人默认的前提，在某个条件下不成立
kind: pattern
tags: [motivation, assumption, rethinking]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Understanding deep learning requires rethinking generalization
  venue: ICLR
  year: 2017
  note: best paper
- title: Are Emergent Abilities of Large Language Models a Mirage?
  venue: NeurIPS
  year: 2023
  note: outstanding paper
status: seed
scope: seed
---

## 什么时候用
领域里有一句“大家都这么说”的话，但没人直接做过干净的检验。research/lit/DOUBTS.md 是现成的靶子清单。

## 最小做法
1. 把前提写成可证伪的一句话。
2. 设计最小的对照实验：只改变前提涉及的一个因素。
3. 若前提不成立，再追问：为什么大家一直以为它成立（评测口径、数据选择、指标形状）。

## 看什么信号
- 最小对照就能推翻前提，并能解释前人为何得出相反结论。

## 常见误读
- 推翻前提需要比提出前提更强的证据：多数据集、多模型、多种子。

## 相关条目
protocol.minimal-pair、lens.metric-sanity
