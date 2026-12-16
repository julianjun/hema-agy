---
id: lens.decode-length
title: 长度限制伪装成推理错误吗
kind: lens
tags: [语言模型, 生成, 推理与决策]
applies_to: [llm, generation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 推理与决策
---

## 什么时候用
答案经常不完整。

## 最小做法
固定提示和解码，对照两种上限并记录停止原因。

## 看什么信号
只在触顶样本改善时单列截断错误。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
