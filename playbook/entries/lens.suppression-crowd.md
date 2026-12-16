---
id: lens.suppression-crowd
title: 抑制是否误删近邻目标
kind: lens
tags: [检测, 推理与决策]
applies_to: [detection]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: What Makes for End-to-End Object Detection?
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/sun21b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
拥挤区漏检高。

## 最小做法
固定候选，改变抑制门槛，联看重复框和新增真阳性。

## 看什么信号
仅重复增加时不支持抑制过强。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
