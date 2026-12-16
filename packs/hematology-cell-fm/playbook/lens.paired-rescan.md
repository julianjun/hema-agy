---
id: lens.paired-rescan
title: 换设备是否一定更差？
kind: lens
family: 不变性与扰动
tags: [真实成像, 跨来源, 任务边界]
applies_to: [classification, representation, domain]
cost: 小样本前向，限单卡 40 分钟
sources:
- title: Leveraging a foundation model zoo for cell similarity search in oncological microscopy across devices.
  venue: Frontiers in Oncology
  year: 2025
  url: "https://doi.org/10.3389/fonc.2025.1480384"
  note: 仅据索引摘要提炼评价情境，不用于借方法
status: seed
scope: seed
---

## 什么时候用
在不同采集设备间对比细胞相似度时。

## 最小做法
优先同一涂片的真实复扫，比较跨设备与设备内重复的一致率。

## 看什么信号
没有成对复扫时只谈来源相关性。

## 证据边界
该探测是从研究情境引出的待检验问题，来源没有验证本课题结论。
