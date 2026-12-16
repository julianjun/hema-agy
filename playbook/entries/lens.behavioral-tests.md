---
id: lens.behavioral-tests
title: 行为测试：最小功能 / 不变性 / 方向性三类测试
kind: lens
family: 不变性与扰动
tags: [checklist, invariance, metamorphic testing, behavioral testing]
applies_to: [classification, segmentation, detection, representation]
cost: 小时级
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  venue: ACL
  year: 2020
  note: best paper；方法从 NLP 移植到视觉
status: seed
scope: seed
---

## 什么时候用
需要系统地问“模型在哪些本该不变的变化下变了、在哪些本该变化的变化下没变”。

## 最小做法
1. 列出任务应满足的性质：对哪些变换应不变（旋转、亮度、轻微平移、采集设备），对哪些应单调变化（目标变大、对比度变强）。
2. 每条性质造一小组成对样本。
3. 统计违反率，按性质列表报告。

## 看什么信号
- 某条“本该不变”的性质违反率高：模型存在可复现、可解释的缺陷，比单个指标更适合做 motivation。

## 常见误读
- 性质要由任务定义而非 AI 想象；若该变化在真实场景中不会出现，违反了也不算痛点。

## 相关条目
lens.corruption-sweep、protocol.minimal-pair
