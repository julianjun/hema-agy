---
id: tool.behavior-grid
title: 能力与测试类型交叉表
kind: tool
tags: [语言模型, 分析工具]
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
总分难反映行为缺口。

## 最小做法
按能力交叉最小功能、等义不变、方向变化三类题，按题族计分。

## 看什么信号
同一模板多次改写只算一个独立家族。
