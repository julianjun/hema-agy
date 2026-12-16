---
id: lens.clever-hans-attribution
title: 聪明汉斯排查：批量看归因，找模型集体在看的“怪地方”
kind: lens
family: 捷径与混杂
tags: [attribution, clever hans, spectral clustering, explanation]
applies_to: [classification, segmentation, detection, representation]
cost: 小时级
sources:
- title: Unmasking Clever Hans predictors and assessing what machines really learn
  venue: Nature Communications
  year: 2019
status: seed
scope: seed
---

## 什么时候用
整体指标不错，但怀疑部分正确预测靠的是水印、标尺、文字、边框等无关线索。

## 最小做法
1. 对正确分类的样本批量计算归因图。
2. 对归因图聚类（谱聚类即可），每簇抽看 10 张原图和归因。
3. 找出归因集中在无关区域的簇，统计其样本占比与来源。
4. 遮掉可疑区域后重测这些样本。

## 看什么信号
- 某簇归因稳定落在无关区域，遮掉后这些样本准确率大降：捷径成立。

## 常见误读
- 归因方法本身可能不可靠，先做 tool.saliency-sanity；只用归因图下结论而不做遮挡验证是常见错误。

## 相关条目
tool.saliency-sanity、pitfall.saliency-as-explanation
