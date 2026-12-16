---
id: lens.flip-direction
title: 翻转改变了方向词吗
kind: lens
tags: [多模态, 视频, 增强副作用]
applies_to: [multimodal, video]
cost: 开发子集先计时，单卡最多 45 分钟
sources:
- title: "Beyond Accuracy: Behavioral Testing of NLP Models with CheckList"
  year: 2020
  venue: ACL
  url: "https://aclanthology.org/2020.acl-main.442/"
  note: 据公开论文题名与摘要提炼的独立诊断，不代表原文验证过这个探测。
status: seed
scope: seed
family: 增强副作用
---

## 什么时候用
文本描述方位或运动。

## 最小做法
原图原文、翻图原文、翻图且同步改词三组配对。

## 看什么信号
同步改词也失效才怀疑方位理解。

## 预算与复验
先在开发集用一个小批估时，按独立组缩样，45 分钟到时停止。用未参与发现的组核对效应和区间，样本不足只记线索。
