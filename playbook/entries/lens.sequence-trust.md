---
id: lens.sequence-trust
title: 短答案是否天然更自信
kind: lens
tags: [语言模型, 生成, 校准与不确定性]
applies_to: [llm, generation]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
- title: On Calibration of Modern Neural Networks
  year: 2017
  venue: ICML
  url: "https://proceedings.mlr.press/v70/guo17a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 校准与不确定性
---

## 什么时候用
生成长度差异大。

## 最小做法
按长度分层比较平均词元对数概率与整答正确率。

## 看什么信号
词元置信与整答正确性可能不同步。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
