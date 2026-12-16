---
id: lens.site-signature
title: 来源指纹：表征里能读出“来自哪家机构/哪台设备/哪批数据”吗
kind: lens
family: 捷径与混杂
tags: [shortcut, confounder, domain shift, linear probe, batch effect]
applies_to: [classification, segmentation, detection, representation]
cost: 分钟级（冻结特征 + 线性探针）
sources:
- title: Shortcut learning in deep neural networks
  venue: Nature Machine Intelligence
  year: 2020
- title: Variable generalization performance of a deep learning model to detect pneumonia in chest radiographs
  venue: PLOS Medicine
  year: 2018
- title: AI for radiographic COVID-19 detection selects shortcuts over signal
  venue: Nature Machine Intelligence
  year: 2021
- title: Current pathology foundation models are unrobust to medical center differences
  venue: arXiv
  year: 2025
  note: arXiv 2501.18055，需核正式出处
status: seed
scope: seed
---

## 什么时候用
数据来自多个来源；预训练表征被当成“通用特征”；跨来源测试掉点但不知道为什么。

## 最小做法
1. 冻结 baseline，提取特征。
2. 训练线性分类器预测“来源”（机构、设备、批次、日期），与预测任务标签的线性探针对比准确率。
3. 对特征做 kNN：看最近邻更常共享来源还是共享类别。
4. 用批次效应指标（tool.batch-effect-metrics）量化来源与类别各自的聚集程度。

## 看什么信号
- 来源可预测性远高于随机，且 kNN 邻居更常同来源：表征被来源信号主导。
- 来源预测越准的模型跨来源掉点越多：形成一条可写进 motivation 的相关性。

## 常见误读
- 来源可预测本身不一定有害：如果来源与标签无关、下游头能忽略它，就不是痛点。必须接着测跨来源性能。
- 颜色归一化后仍可预测不代表归一化没用，可能信号在纹理或尺度里。

## 相关条目
tool.batch-effect-metrics、lens.leave-one-domain-out、fix.input-normalization
