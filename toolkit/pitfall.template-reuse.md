---
id: pitfall.template-reuse
title: 改写题跨集合重复
kind: pitfall
tags: [语言模型, 常见误判]
applies_to: [llm]
cost: 优先复用已批准的开发集输出，超预算先缩小样本
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
---

## 什么时候用
微调题来自模板。

## 最小做法
按生成模板、实体和近义题分组后分别算已见与未见族。

## 看什么信号
只在已见题族好转时限制泛化结论。
