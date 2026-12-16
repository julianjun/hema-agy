---
id: lens.few-label-control
title: 少量标签究竟补了什么？
kind: lens
family: 分布偏移与迁移
tags: [真实成像, 跨来源, 任务边界]
applies_to: [classification, representation, domain]
cost: 冻结特征后，限 20 分钟
sources:
- title: Improving the generalizability of white blood cell classification with few-shot domain adaptation.
  venue: Journal of Pathology Informatics
  year: 2024
  url: "https://doi.org/10.1016/j.jpi.2024.100405"
  note: 仅据索引摘要提炼评价情境，不用于借方法
status: seed
scope: seed
---

## 什么时候用
比较使用少量目标标注与完全不接触目标标注时。

## 最小做法
冻结模型，按相同患者数比较源内增标与目标支持集增标，测试组独立。

## 看什么信号
若等量源标注也能抹平差距，域特异解释变弱。

## 证据边界
该探测是从研究情境引出的待检验问题，来源没有验证本课题结论。
