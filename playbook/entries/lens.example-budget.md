---
id: lens.example-budget
title: 多放示例是否挤掉关键信息
kind: lens
tags: [语言模型, 小样本迁移, 规模与数据量]
applies_to: [llm, fewshot]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 规模与数据量
---

## 什么时候用
上下文接近上限。

## 最小做法
记录实际送入的词元，比较加示例与等长中性占位。

## 看什么信号
等长也下降时核查截断和位置。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
