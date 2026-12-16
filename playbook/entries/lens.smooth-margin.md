---
id: lens.smooth-margin
title: 平滑后哪些间距变窄
kind: lens
tags: [标签噪声, 分类, 训练动态]
applies_to: [noise, classification]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: To Smooth or Not? When Label Smoothing Meets Noisy Labels
  year: 2022
  venue: ICML
  url: "https://proceedings.mlr.press/v162/wei22b.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 训练动态
---

## 什么时候用
有平滑与普通训练日志。

## 最小做法
对齐更新次数，分干净和错标子集比较正确类分差。

## 看什么信号
全体等比缩小时先查置信尺度。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
