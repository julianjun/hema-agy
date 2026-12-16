---
id: fix.canonical-answer
title: 固定答案格式
kind: fix
tags: [语言模型, 简单对照]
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
解析失败占比高。

## 最小做法
在不改变题义下要求一行指定格式，另报无法解析比例。

## 看什么信号
格式合规提高但语义错误不变时只报流程收益。
