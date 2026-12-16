---
id: lens.gradient-conflict
title: 新旧目标的梯度方向是否冲突
kind: lens
tags: [持续学习, 小样本迁移, 优化与损失曲面]
applies_to: [continual, fewshot]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: Addressing Catastrophic Forgetting in Few-Shot Problems
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/yap21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 优化与损失曲面
---

## 什么时候用
可取旧任务允许保留样本。

## 最小做法
同层对新旧平衡批算梯度余弦，与旧任务内部批间值比。

## 看什么信号
随机批也同样分散时方向证据弱。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
