---
id: pattern.instruction-switch
title: 从标准题高分追到遵循约束
kind: pattern
tags: [语言模型, 追溯影响]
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
答案可能来自记忆。

## 最小做法
保持事实不变，把任务从求正确改为找错误，随机化标签名称。

## 看什么信号
仅遵循原问法时先查指令理解。
