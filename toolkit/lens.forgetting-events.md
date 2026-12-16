---
id: lens.forgetting-events
title: 遗忘事件：哪些样本学会了又忘掉
kind: lens
family: 训练动态
tags: [forgetting, training dynamics, unforgettable examples]
applies_to: [classification]
cost: 一次训练（记录逐样本对错）
sources:
- title: An Empirical Study of Example Forgetting during Deep Neural Network Learning
  venue: ICLR
  year: 2019
status: seed
scope: seed
---

## 什么时候用
想区分“稳定学会”“反复摇摆”“从未学会”的样本，找训练中的冲突。

## 最小做法
1. 每个 epoch 记录每个样本是否预测正确。
2. 统计从对变错的次数。
3. 按类别、来源、子群汇总遗忘次数。

## 看什么信号
- 某个子群遗忘次数高：与其他子群的梯度冲突，可能是伪相关或标注不一致的信号。

## 常见误读
- 遗忘统计依赖批大小与数据顺序，比较时固定。

## 相关条目
lens.data-cartography
