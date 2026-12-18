---
name: MDS-BM
aliases: mds-bm, mds_bm
path: /public/home/jjhe/dataset/mds_bm
updated: 2026-12-18
---
# MDS-BM

一句话：骨髓形态图，32 种目录标签 · 25,009 张 · nature.com

## 适合做什么
> 以下为资料整理意见，研究员的判断单独保存在看板。

**骨髓形态分类**。按母图追溯，原包与后制版本不重复计数。

## 基本情况
- [来源页面](https://www.nature.com/articles/s41597-025-06027-z) · 具体数据许可待核。公开链接不代表可以再分发或用于训练。
- 核查范围为 25,009 张。常见尺寸为 147 × 147 像素（1,411 张，宽 × 高）。
- 按原始标签计数，Mature lymphocyte 4,112、Late erythroblast 3,767、Smudge cell 3,127、Intermediate erythroblast 2,310、Band neutrophil 2,243、Segmented neutrophil 1,803、Neutrophilic metamyelocyte 1,347、Myeloblast 1,192、Neutrophilic myelocyte 873、Monocyte 787、Early erythroblast 786、Promyelocyte 472、Dysplastic erythroblast 464、Small megakaryocyte 294、Plasma cell 239、Micromegakaryocyte 210、Dysplastic granulocyte 200、Eosinophilic metamyelocyte 156、Mitosis 130、Segmented eosinophil 100、Segmented basophil 90、Band eosinophil 59、Unclassified cell 55、Proerythroblast 50、Eosinophilic myelocyte 45、Promonocyte 33、Blast, NOC 22、Monoblast 19、Megakaryocyte 16、Megaloblastic late erythroblast 4、Histiocyte 3、Dysplastic megakaryocyte 1。
- 当前输入未连接到明确的训练或测试名单，未自行划分。
- 患者分组未核实，不能按图像数量推算独立患者数。

## 标注质量（看过样图后写）
区分 main 和 add 的采集记录。表中有细胞直径信息，不能把拍摄分辨率当作细胞物理大小。

## 同行怎么用（Codex 查，作参考）
发布的 info_main 和 info_add 分别记录采集信息，两个来源目录不能假定为独立测试集。暂无核实到与本版本同口径的性能数值。

## 已知的坑和处理办法（按同行常见做法，写明局限）
先按来源、整组样本和重复清单检查训练与留出是否重合。查重不能排除缩放、裁剪或同一患者的其他图像。

## 查重
- 2026-12-17 按解码后三通道像素的 SHA-256 和宽高核对，完全相同的有 **0 组**，按指纹合并计数有 25,009 种像素内容。
- 没有两份可比的划分，跨划分情况未知。
- 每种像素取一个代表，比较 64 位差异哈希，距离不超过 3 的有 5,448 对。这是待核候选，不能据此删图。

## 处理过的版本
| 版本 | 路径 | 做了什么 | 当时为了什么（哪一轮） | 换用途时要注意 |
|---|---|---|---|---|
| 下载原包 | `mds_bm/raw/` | dataset_BM_cell_MDS.zip | 只读建档，未训练或改划分 | 按母图追溯，原包与后制版本不重复计数。 |
| MDS 核对清单 | `runs/R001/E4/20261217-140604-others/MDS.json` | 训练 17,501、测试 7,500（张）。发布图整张 → 双三次缩放到 224²，未再裁框。 | R001 E4 / R002 E4 · 库内全量和少样本、R001 E4 / R002 E4 · 跨域零样本 | 骨髓细胞图。原 32 类，排除每类少于 5 张的 3 类共 8 张，余 29 类按母图和近重复分组七三分。与 BMC 只比共同五类。 |

## 样图
本机可查看 20 张预览。来源记录和样图编号保存在服务器。仅用于核对文件与标注，未做临床复标。

本地预览在 `runs/_samples/mds-bm/`，查重与来源清单在 `runs/_dedup/mds-bm/`。

2026-12-18 在看板「实验数据核对」按 MDS 查看同一行的发布图和输入缓存。
