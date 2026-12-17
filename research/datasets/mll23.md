---
name: MLL23
aliases: mll23
path: /public/home/jjhe/dataset/mll23
updated: 2026-12-17 01:00
---
# MLL23

一句话：18 个外周血形态类别 · 41,621 张 · zenodo.org

## 适合做什么
> 以下为资料整理意见，研究员的判断单独保存在看板。

**细胞分类**。按母图追溯，原包与后制版本不重复计数。

## 基本情况
- [来源页面](https://zenodo.org/records/14277609) · CC BY 4.0。
- 核查范围为 41,621 张。尺寸为 288 × 288 像素（宽 × 高）。
- 按原始标签计数，myeloblast 8,606、neutrophil_segmented 7,170、lymphocyte 5,532、hairy_cell 3,265、monocyte 2,510、eosinophil 2,448、normoblast 2,071、promyelocyte_atypical 2,033、lymphocyte_large_granular 1,849、plasma_cell 1,658、smudge_cell 988、myelocyte 747、promyelocyte 745、neutrophil_band 687、basophil 616、metamyelocyte 483、lymphocyte_neoplastic 180、lymphocyte_reactive 33。
- 当前输入未连接到明确的训练或测试名单，未自行划分。
- 患者分组未核实，不能按图像数量推算独立患者数。

## 标注质量（看过样图后写）
按源 ZIP 与类别目录追溯。文献中的匿名实验室数据可能与此发布有关，未证明彼此独立。

## 同行怎么用（Codex 查，作参考）
Zenodo 发布按形态组织。[DinoBloom 原文](https://arxiv.org/pdf/2404.05022) 文中 LA 只给出约数，不能据此认定逐图相同。暂无核实到与本版本同口径的性能数值。

## 已知的坑和处理办法（按同行常见做法，写明局限）
先按来源、整组样本和重复清单检查训练与留出是否重合。查重不能排除缩放、裁剪或同一患者的其他图像。

## 查重
- 2026-12-17 按解码后三通道像素的 SHA-256 和宽高核对，完全相同的有 **0 组**，按指纹合并计数有 41,621 种像素内容。
- 没有两份可比的划分，跨划分情况未知。
- 每种像素取一个代表，比较 64 位差异哈希，距离不超过 3 的有 427 对。这是待核候选，不能据此删图。

## 处理过的版本
| 版本 | 路径 | 做了什么 | 当时为了什么（哪一轮） | 换用途时要注意 |
|---|---|---|---|---|
| 下载原包 | `mll23/raw/` | raw 下 18 个按类分包的 ZIP | 只读建档，未训练或改划分 | 按母图追溯，原包与后制版本不重复计数。 |
| R001 分层划分 | `runs/R001/E1/20261217-135710-shared/MLL.json` | 427 对近重复候选通过连通分组一起划分，不据此删图。 | E1、E3、E4 | 训练 33,297，测试 8,324。无患者级保证。 |
| R002 训练池 | `runs/R002/E1/20261218-020622-pool/train_pool_100k.parquet` | R001 训练折按类抽 14,000 张。 | 续训及染色供体 | 同目录 images.npy 为 224×224 RGB 缓存，行号与清单一致。后续留出需核对母图。 |

## 样图
本机可查看 20 张预览。来源记录和样图编号保存在服务器。仅用于核对文件与标注，未做临床复标。

本地预览在 `runs/_samples/mll23/`，查重与来源清单在 `runs/_dedup/mll23/`。
