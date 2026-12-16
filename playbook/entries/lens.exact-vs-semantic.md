---
id: lens.exact-vs-semantic
title: 格式还是语义导致失分
kind: lens
tags: [语言模型, 评测口径]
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
family: 评测口径
---

## 什么时候用
答案有多种写法。

## 最小做法
比较精确匹配与事先锁定的等义规范化，盲审不一致项。

## 看什么信号
放宽后把错误单位也接受则撤销规则。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
