---
id: protocol.naive-fix-battery
title: 简单修复全家桶：痛点第③条的标准做法
kind: protocol
tags: [naive fixes, pain criteria, baselines]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Last Layer Re-Training is Sufficient for Robustness to Spurious Correlations
  venue: ICLR
  year: 2023
- title: In Search of Lost Domain Generalization
  venue: ICLR
  year: 2021
  note: 精心调参的 ERM 常常追平复杂方法
status: seed
scope: seed
---

## 什么时候用
准备把一个发现升级为痛点时。

## 最小做法
1. 用 `rh playbook list --kind fix` 列出所有简单修复，按与痛点的相关性选至少两种（领域内常见做法 + 外领域常见做法各一）。
2. 真跑，并用 `rh pain fix PAIN-xxx --fix … --exp EXP-xxx --result …` 登记。
3. 一定包括“把 baseline 调好”和“加数据”（数据量曲线）两种对照。

## 看什么信号
- 简单修复只能部分缓解，或缓解时引入新问题：第③条成立。
- 简单修复完美解决：判为“工程可解”，单独存放（痛点大+简单方法完美解决也可以是好文章）。

## 常见误读
- 修复要调过参数；只跑一个默认设置不算试过。

## 相关条目
fix.tune-the-baseline、lens.data-scaling-curve
