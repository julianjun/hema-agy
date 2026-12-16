---
id: lens.error-overlap
title: 错误重叠：不同 baseline 错的是不是同一批样本
kind: lens
family: 错误结构
tags: [error consistency, model comparison, kappa]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟级
sources:
- title: "Beyond accuracy: quantifying trial-by-trial behaviour of CNNs and humans by measuring error consistency"
  venue: NeurIPS
  year: 2020
status: seed
scope: seed
---

## 什么时候用
有两个以上 baseline（如两代模型）；想知道新方法修好了什么、没修好什么。

## 最小做法
1. 在同一测试集上列出每个模型的逐样本对错。
2. 计算误差一致性（超出随机预期的一致程度），列出“都错”“只有 A 错”“只有 B 错”三组。
3. 抽看“都错”的样本，找共同点。

## 看什么信号
- 两代 baseline 都错的样本集中在某类条件：说明新一代没有解决这个问题，是很好的痛点候选。
- 新模型修好的样本与引入的新错误同样多：改进可能只是换了一批错。

## 常见误读
- 两模型准确率很高时，重叠自然大，必须与随机预期比较。

## 相关条目
lens.slice-discovery、protocol.two-baseline-replication
