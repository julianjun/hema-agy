---
name: Neutrophil Abnormalities Barrera 2024
aliases: neutrophil-abnormalities-barrera-2024, neutrophil_abnormalities_barrera_2024
path: /public/home/jjhe/dataset/neutrophil_abnormalities_barrera_2024
updated: 2026-12-17 01:00
---
# Neutrophil Abnormalities Barrera 2024

一句话：7 种中性粒细胞相关目录码 · 5,605 张 · data.mendeley.com

## 适合做什么
> 以下为资料整理意见，研究员的判断单独保存在看板。

**中性粒细胞异常分类**。按母图追溯，原包与后制版本不重复计数。

## 基本情况
- [来源页面](https://data.mendeley.com/datasets/rh3jw43hjs/1) · CC BY 4.0。
- 核查范围为 5,605 张。常见尺寸为 360 × 363 像素（5,578 张，宽 × 高）。
- 按原始标签计数，NEU 4,595、HYP 494、CRY 191、DB 139、BAC 73、HJBLI 71、GBI 42。
- 当前输入未连接到明确的训练或测试名单，未自行划分。
- 患者分组未核实，不能按图像数量推算独立患者数。

## 标注质量（看过样图后写）
保留 BAC、GBI 等原始类别缩写。与 Acevedo 有相同像素，独立外测须排查母图。

## 同行怎么用（Codex 查，作参考）
按发布包的原类别汇总，目录码含义以作者字典为准。暂无核实到与本版本同口径的性能数值。

## 已知的坑和处理办法（按同行常见做法，写明局限）
先按来源、整组样本和重复清单检查训练与留出是否重合。查重不能排除缩放、裁剪或同一患者的其他图像。

## 查重
- 2026-12-17 按解码后三通道像素的 SHA-256 和宽高核对，完全相同的有 **20 组**，按指纹合并计数有 5,584 种像素内容。
- 没有两份可比的划分，跨划分情况未知。
- 每种像素取一个代表，比较 64 位差异哈希，距离不超过 3 的有 13 对。这是待核候选，不能据此删图。
- 与其他卡片共享的像素内容有Acevedo PBC 33 种、WBCAtt 33 种、HemBLIP annotation CSV 28 种、LZF5411 WBC Detection 8 种、TXL-PBC 2 种。同一母图可能重复出现在多对关系里。

## 处理过的版本
| 版本 | 路径 | 做了什么 | 当时为了什么（哪一轮） | 换用途时要注意 |
|---|---|---|---|---|
| 下载原包 | `neutrophil_abnormalities_barrera_2024/raw/` | Dataset_NeuNN.zip | 只读建档，未训练或改划分 | 按母图追溯，原包与后制版本不重复计数。 |

## 样图
本机可查看 20 张预览。来源记录和样图编号保存在服务器。仅用于核对文件与标注，未做临床复标。

本地预览在 `runs/_samples/neutrophil-abnormalities-barrera-2024/`，查重与来源清单在 `runs/_dedup/neutrophil-abnormalities-barrera-2024/`。
