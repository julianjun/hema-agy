---
id: lens.fixed-source-head
title: 论文中的外部优势能否迁移到固定分类头？
kind: lens
family: 分布偏移与迁移
tags: [真实成像, 跨来源, 任务边界]
applies_to: [classification, representation, domain]
cost: 冻结特征后，限 20 分钟
sources:
- title: Target-Independent Domain Adaptation for WBC Classification Using Generative Latent Search.
  venue: TMI
  year: 2020
  url: "https://doi.org/10.1109/tmi.2020.3009029"
  note: 仅据索引摘要提炼评价情境，不用于借方法
status: seed
scope: seed
---

## 什么时候用
讨论无需目标数据的白细胞跨库分类时。

## 最小做法
把目标库内拟合与零目标标签分开报，源头只在源库验证。

## 看什么信号
若两者同向也保留成功反例，禁止用目标测试调参。

## 证据边界
该探测是从研究情境引出的待检验问题，来源没有验证本课题结论。
