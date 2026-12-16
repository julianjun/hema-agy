---
id: lens.stain-scanner-signature
title: 染色与成像指纹：表征能否读出染色批次、显微镜、相机、数据集
kind: lens
family: 捷径与混杂
tags: [stain, scanner, site signature, blood smear]
applies_to: [representation, classification]
cost: 分钟级
sources:
- title: Shortcut learning in deep neural networks
  venue: Nature Machine Intelligence
  year: 2020
status: seed
scope: seed
---

## 什么时候用
多个公开血涂片数据集混合预训练或评测；跨数据集测试掉点。

## 最小做法
1. 冻结 DinoBloom / RedDino，提取同一类细胞在不同数据集上的特征。
2. 线性探针预测“来自哪个数据集”，与预测细胞类别对比。
3. 只取同一类别的细胞重复，排除类别组成差异的干扰。
4. 配合 lens.batch-effect-metrics 画来源混合与类别保持的权衡。

## 看什么信号
- 同类细胞也能被准确分到来源数据集：表征含强来源信号。
- 来源信号强的模型跨数据集掉点更多。

## 常见误读
- 不同数据集的类别定义与标注标准可能不同，先对齐类别。

## 相关条目
lens.site-signature、fix.stain-normalization
