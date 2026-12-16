---
name: BoneMarrowWSI Pediatric 2026 v6
aliases: bonemarrowwsi-pediatric-2026-v6, bonemarrowwsi_pediatric_2026_v6
path: /public/home/jjhe/dataset/bonemarrowwsi_pediatric_2026_v6
updated: 2026-12-17 01:00
---
# BoneMarrowWSI Pediatric 2026 v6

一句话：全片未到齐 ｜ 114 份 DICOM 标注 · IDC v25

## 适合做什么
> 以下为资料整理意见，研究员的判断单独保存在看板。

**切片标注索引**。等待完整原片，现有标注不代表已具备图像。

## 基本情况
- [来源页面](https://zenodo.org/records/22818005) · Zenodo 记录标 CC BY 4.0，另需核对原集合条款。
- 核查范围为 114 份标注。未取得完整切片尺寸。
- 未使用恢复或推算的划分。
- 标注与全片的对应关系待核。

## 标注质量（看过样图后写）
本地清点到 114 份 DICOM 标注文件，未确认有完整全切片。遵守已暂缓全量下载的记录，未使用 range_cache、已有 ROI 或后制拼图。

## 同行怎么用（Codex 查，作参考）
Zenodo v6 是 IDC 数据入口。须先对应标注和切片的来源标识，现有份数不代表患者数。暂无核实到与本版本同口径的性能数值。

## 已知的坑和处理办法（按同行常见做法，写明局限）
不依据局部缓存推算全片覆盖率。

## 查重
- 没有完整原图，未开展图像查重。没有将局部缓存或派生图块作为输入。

## 处理过的版本
| 版本 | 路径 | 做了什么 | 当时为了什么（哪一轮） | 换用途时要注意 |
|---|---|---|---|---|
| 仅清单和标注 | `bonemarrowwsi_pediatric_2026_v6/raw/` | raw/consensus_ann 与 IDC v25 下载清单 | 只读建档，未训练或改划分 | 等待完整原片，现有标注不代表已具备图像。 |

## 样图
无完整原图，未生成样图。
