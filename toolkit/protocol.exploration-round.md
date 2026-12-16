---
id: protocol.exploration-round
title: 一轮探索：多生成、去重、两两比较、挑多样的
kind: protocol
tags: [exploration, portfolio, tournament, diversity]
applies_to: [classification, segmentation, detection, representation]
cost: "—"
sources:
- title: Towards an AI co-scientist
  venue: arXiv
  year: 2025
  note: Google 技术报告：生成-自审-锦标赛排序-进化
- title: Can LLMs Generate Novel Research Ideas? A Large-Scale Human Study with 100+ NLP Researchers
  venue: ICLR
  year: 2025
  note: LLM 想法更新颖但可行性弱、重复多
status: seed
scope: seed
---

## 什么时候用
每次开始探索。目的是避免“想来想去就那几个”。

## 最小做法
1. 盲想 + 文献对照，生成 20 个以上候选实验，每个标注镜头家族。
2. 去重：同一镜头、同一对照的合并。
3. 两两比较排序（信息量 / 成本 / 与约束的符合度），不要一次性打分。
4. 按镜头家族挑出覆盖面最广的 5–8 个，写预期后登记。
5. 跑完对照 `toolkit/INDEX.md`，看哪些类别的镜头还没用过。

## 看什么信号
- 一轮结束后至少覆盖 4 个以上镜头家族，且有 1–2 个来自外部检索的新工具。

## 常见误读
- 两两比较时容易偏向熟悉的方向，排序前打乱顺序。

## 相关条目
protocol.blind-then-literature、protocol.preregister-expectation
