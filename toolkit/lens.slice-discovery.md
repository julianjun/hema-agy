---
id: lens.slice-discovery
title: 错误切片发现：自动找出模型系统性失败的子群
kind: lens
family: 错误结构
tags: [slice discovery, systematic errors, clustering]
applies_to: [classification, segmentation, detection, representation]
cost: 小时级
sources:
- title: "Domino: Discovering Systematic Errors with Cross-Modal Embeddings"
  venue: ICLR
  year: 2022
  note: oral
- title: Distilling Model Failures as Directions in Latent Space
  venue: ICLR
  year: 2023
status: seed
scope: seed
---

## 什么时候用
没有现成的分组属性，但怀疑错误不是随机分布的。

## 最小做法
1. 用通用嵌入（可选图文嵌入）表示验证集样本。
2. 在“嵌入 + 是否预测错”的空间里聚类，找错误率高且内聚的簇。
3. 每簇抽看 20 张，用一句话描述它们的共同点。
4. 在独立测试集上验证该描述对应的子群确实更差。

## 看什么信号
- 能用一句话描述、并在新数据上复现的高错误子群：可以成为发现。

## 常见误读
- 聚类总能找出“错误多”的簇，不复现的切片是噪声。必须留出数据验证。

## 相关条目
lens.spurious-group、lens.error-overlap
