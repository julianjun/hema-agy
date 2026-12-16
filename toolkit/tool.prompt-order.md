---
id: tool.prompt-order
title: 示例顺序敏感度
kind: tool
tags: [语言模型, 小样本迁移, 外域诊断]
applies_to: [llm, fewshot]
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
少样本提示方差大。

## 最小做法
固定示例集合，做循环移位并交替末位类别，记录每题回答分布。

## 看什么信号
答案随末位标签走提示近因偏置。
