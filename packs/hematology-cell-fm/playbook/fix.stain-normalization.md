---
id: fix.stain-normalization
title: 染色归一化：Reinhard、Macenko 等颜色归一化与颜色增强
kind: fix
tags: [stain normalization, color augmentation, Macenko, Reinhard]
applies_to: [classification, representation]
cost: 分钟到小时级
sources:
- title: Color Transfer between Images
  venue: IEEE Computer Graphics and Applications
  year: 2001
  note: Reinhard 方法
- title: A method for normalizing histology slides for quantitative analysis
  venue: ISBI
  year: 2009
  note: Macenko 方法
status: needs_check
scope: seed
---

## 什么时候用
任何与染色、来源有关的痛点。审稿人最先会问。

## 最小做法
1. 试 Reinhard、Macenko 两种归一化（参考图换 2–3 张）。
2. 试强颜色增强（HSV 抖动）。
3. 看来源可预测性与跨数据集指标。

## 看什么信号
- 归一化后来源仍可预测、跨数据集掉点仍大：来源信号不只在颜色里（如形状、尺度、模糊）。

## 常见误读
- 归一化可能损伤颜色相关的诊断线索（如颗粒、胞质颜色），要单独看相关类别。

## 相关条目
fix.input-normalization、protocol.naive-fix-battery

## 来源限制
已核对两篇题名。两者发表渠道不在当前借鉴方法的名单中，只作历史比较线索。保留待核状态，不能凭这一条选定新方法。颜色操作也可能改变类别语义，实验须单独说明适用范围。
