---
id: lens.answer-ambiguity
title: 标准答案是否唯一
kind: lens
tags: [语言模型, 标注协议与分歧]
applies_to: [llm]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 标注协议与分歧
---

## 什么时候用
评测涉及开放回答。

## 最小做法
独立列出可接受答案，盲审模型特有表达与随机正确样例。

## 看什么信号
多个等价答案占主导时单参考误差偏高。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
