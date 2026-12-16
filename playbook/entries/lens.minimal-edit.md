---
id: lens.minimal-edit
title: 解释提到的条件真的必要吗
kind: lens
tags: [语言模型, 可解释性, 特征归因与反事实]
applies_to: [llm, explain]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
- title: A Language for Counterfactual Generative Models
  year: 2021
  venue: ICML
  url: "https://proceedings.mlr.press/v139/tavares21a.html"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 特征归因与反事实
---

## 什么时候用
模型附带文字理由。

## 最小做法
只改理由中声称关键的条件并配无关改写，事先确定答案应变的方向。

## 看什么信号
无关改写影响更大时理由可信度低。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
