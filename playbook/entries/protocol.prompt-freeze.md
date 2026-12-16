---
id: protocol.prompt-freeze
title: 提示词与评分器分离
kind: protocol
tags: [语言模型, 可信比较]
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
开发时反复改提示。

## 最小做法
开发集锁提示、解码和评分模板，独立题族一次比较并抽审评分冲突。

## 看什么信号
仅自动裁判偏好不能代替逐项正确性。
