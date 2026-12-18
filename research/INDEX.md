# 课题索引（自动生成，勿手改）

课题：**面向血细胞显微图像的基础大模型算法研究** · 目标 MICCAI 2027

先读 [BRIEF.md](BRIEF.md)（课题、目标、约束）。每一轮在 `rounds/R00x/`：ask.md 是研究员原话，plan.md 是 Gemini 的方案，review.md 是 Codex 的审稿，approval.json 是研究员的批准，results.md 只有事实，observations.md 是 Gemini 找到的意外，check.md 是 Codex 的核对，reply.md 是 Gemini 对核对的回应。

## 现在轮到谁

- R003 · 运行中：运行中 E3、E4
- R003 · 执笔方：有结果还没看 E1、E2
- R002 · 你：挑线索 O2、O3、O4、O5、O6
- R001 · 你：挑线索 O1、O2、O3、O4、O5、O6、O7

## 所有轮次

| 轮次 | 主题 | 状态 |
|---|---|---|
| [R003](rounds/R003/) | R003 · 实验方案（终版）：新锁定协议下的基础模型全景体检、客观染色探查与五路 DINOv2 … | 运行中 E3、E4 · 有结果还没看 E1、E2 |
| [R002](rounds/R002/) | R002 · 实验方案（终版）：针对 DinoBloom 与 RedDino 短板的 DINOv2… | 挑线索 O2、O3、O4、O5、O6 |
| [R001](rounds/R001/) | R001 · 实验方案（终版）：血细胞基础模型的颜色/染色偏移诊断与全课题数据集分工 | 挑线索 O1、O2、O3、O4、O5、O6、O7 |

## 按研究员回答执行的调整

- R001 E1 · 2026-12-17 13:57 · 按研究员 12 月 17 日选 A，保留 TestA，隔离 Raabin Train 的 1148、2141、2127。，见 [原问题和回答](rounds/R001/answers.json)
- R001 E3 · 2026-12-17 13:57 · 按研究员 12 月 17 日选 A，保留 TestA，隔离 Raabin Train 的 1148、2141、2127。，见 [原问题和回答](rounds/R001/answers.json)
- R001 E3 · 2026-12-17 13:58 · 按研究员 12 月 17 日选 A，保留 TestA，隔离 Raabin Train 的 1148、2141、2127。，见 [原问题和回答](rounds/R001/answers.json)
- R001 E4 · 2026-12-17 14:00 · 按研究员 12 月 17 日选 A，保留 TestA，隔离 Raabin Train 的 1148、2141、2127。，见 [原问题和回答](rounds/R001/answers.json)

## 线索库

研究员挑过的发现在 [LINES.md](LINES.md)（只作参考，设计新实验时先独立构思）；每条的来龙去脉（当时的实验、结果、核对）在 [leads/](leads/)。

## 数据集

- [PROTOCOL](datasets/PROTOCOL.md)：
- [Acevedo PBC](datasets/acevedo-pbc.md)：外周血单细胞，8 个类别目录 · 17,092 张 · data.mendeley.com
- [ALL-IDB1 · 多类语义分割版](datasets/all-idb1-seg.md)：多细胞视野和非重叠小块两套 · 106 条 · 语义·多类 · 红细胞、白细胞、血小板
- [ALLocate 2026 public subset](datasets/allocate-2026-public-subset.md)：去标识公开子集，20 幅视野 · 20 张 · zenodo.org
- [AML-Hehr](datasets/aml-hehr.md)：189 名患者，4 种 AML 亚型及对照 · 81,214 张 · cancerimagingarchive.net
- [AML-Matek](datasets/aml-matek.md)：15 类外周血单细胞 · 18,365 张 · cancerimagingarchive.net
- [AneRBC-I 和 II · Anemic / Healthy](datasets/anerbc.md)：I 为密集视野，II 为同视野网格图块，两组均多细胞 · 13,000 条 · 语义·带灰阶和彩色边缘 · 红细胞为主的黑色区域
- [APL-AML](datasets/apl-aml.md)：10 张解码失败 ｜ 106 名患者，APL 与 AML · 25,714 张 · doi.org
- [Aslan BCDD](datasets/aslan-bcdd.md)：红细胞和白细胞混合视野 · 100 张 · github.com
- [B-ALL · Leukemia Segmentation 转存版](datasets/ball-seg.md)：以目标细胞为主的局部图 · 3,256 条 · 自动去背景 · 保留的细胞外观
- [BBBC041Seg](datasets/bbbc041seg.md)：混合血细胞原图与掩膜 · 1,328 张 · github.com
- [BCCD](datasets/bccd.md)：红细胞、白细胞和血小板检测 · 364 张 · github.com
- [Bio-Net](datasets/bio-net.md)：跨划分重复 133 组 ｜ 4 类分类图与混合检测图 · 7,561 张 · github.com
- [Blood5 2026](datasets/blood5-2026.md)：跨划分重复 447 组 · 上游已加工 ｜ 五类成熟白细胞 · 25,872 张 · zenodo.org
- [BloodMNIST](datasets/bloodmnist.md)：跨划分重复 9 组 · 上游已加工 ｜ 8 类，28 像素发布版 · 17,092 张 · zenodo.org
- [BM-Cells49](datasets/bm-cells49.md)：骨髓视野，49 类实例 · 2,466 张 · doi.org
- [BMC](datasets/bmc.md)：跨划分重复 1 组 · 上游已加工 ｜ 骨髓细胞，21 类，HF 分发版 · 171,374 张 · huggingface.co
- [BMCD-FGCD](datasets/bmcd-fgcd.md)：跨划分重复 134 组 ｜ 骨髓细胞，32 种实见目录码 · 92,335 张 · github.com
- [BoneMarrowWSI Pediatric 2026 v6](datasets/bonemarrowwsi-pediatric-2026-v6.md)：全片未到齐 ｜ 114 份 DICOM 标注 · IDC v25
- [C-NMC 2019](datasets/c-nmc-2019.md)：跨划分重复 6 组 ｜ ALL 与正常细胞挑战赛 · 15,114 张 · cancerimagingarchive.net
- [cAItomorph](datasets/caitomorph.md)：仅测试 ｜ 患者级测试集，409 人、18 种细诊断 · 201,560 张 · nefeli.helmholtz-munich.de
- [CytoData](datasets/cytodata.md)：有划分的 4,994 张与大量候选图 · 558,762 张 · pmc.ncbi.nlm.nih.gov
- [CytologIA](datasets/cytologia.md)：跨划分重复 53 组 ｜ 23 类血涂片，75,437 个框 · 69,168 张 · data.gouv.fr
- [Elsafty RBCs for AI](datasets/elsafty-rbc.md)：51 包校验通过 · 25 人 · 9 类原窗去重后 240,469 张 · 1,003,813 对分割窗，固定子集 25,000 张
- [erythrocytesIDB 1 / 2 / 3](datasets/erythrocytesidb.md)：IDB1 大视野及单细胞窗，IDB2 大视野，IDB3 小图 · 901 条 · 语义·总层及三个独立形态层 · 红细胞总体、圆形、细长形及其他形态
- [Haemorasis](datasets/haemorasis.md)：原片抽查 ｜ 353 张大幅血涂片 TIFF · EBI
- [HemBLIP annotation CSV](datasets/hemblip-annotation-csv.md)：跨划分重复 1 组 ｜ 文本扩展，14,659 条主表记录与 185 条图谱记录 · 7,037 条匹配 · arxiv.org
- [HRLS](datasets/hrls.md)：9 个目录类的高分辨率血细胞 · 16,027 张 · figshare.com
- [KRD-WBC](datasets/krd-wbc.md)：3 行 ID 错拼 ｜ 5 类白细胞，600 对图像与掩膜 · 600 张 · data.mendeley.com
- [KU-Optofil PBC](datasets/ku-optofil-pbc.md)：13 个类别目录，276 个患者编号 · 31,488 张 · zenodo.org
- [LeukemiaAttri](datasets/leukemiaattri.md)：跨划分重复 3 组 ｜ 11 个采集条件的显微图与属性 · 25,780 张 · drive.google.com
- [LISC](datasets/lisc.md)：上游已加工 ｜ 维护者发布的裁剪版，5 类 · 257 张 · users.cecs.anu.edu.au
- [LLC 2024 v2](datasets/llc-2024-v2.md)：按 0、1、9999 三个代码分组 · 17,826 张 · data.mendeley.com
- [LZF5411 WBC Detection](datasets/lzf5411-wbc-detection.md)：2 个零面积框 · 上游已加工 ｜ 整合检测集，5 类白细胞 · 4,983 张 · github.com
- [MD-2019 · Abbas 与 Dijkstra](datasets/md-2019.md)：多细胞视野 · 883 条 · 语义·混合暗染区 · 疟原虫、白细胞及碎屑
- [MDS-BM](datasets/mds-bm.md)：骨髓形态图，32 种目录标签 · 25,009 张 · nature.com
- [MLL23](datasets/mll23.md)：18 个外周血形态类别 · 41,621 张 · zenodo.org
- [MM-MCD · Figshare v2](datasets/mm-mcd.md)：多目标大视野 · 2,840 条 · 对象轮廓及栅格附件·实例完整性未定 · 骨髓细胞，原始框码与分割码分开
- [MP-IDB · YOLO 转换版](datasets/mp-idb-yolo.md)：多细胞显微视野 · 209 条 · 实例·YOLO 多边形 · 疟原虫相关病灶
- [Multi-focus WBC](datasets/multi-focus-wbc.md)：34,957 个编号组，每组 10 个焦面 · 349,570 张 · nature.com
- [Neutrophil Abnormalities Barrera 2024](datasets/neutrophil-abnormalities-barrera-2024.md)：7 种中性粒细胞相关目录码 · 5,605 张 · data.mendeley.com
- [NuClick-WBC](datasets/nuclick-wbc.md)：白细胞分割，含重叠场景 · 1,470 张 · github.com
- [PCMMD](datasets/pcmmd.md)：检测视野和浆细胞分割两部分 · 4,402 张 · data.mendeley.com
- [Raabin Leukemia](datasets/raabin-leukemia.md)：4 种白血病来源的显微视野 · 12,549 张 · raabindata.com
- [Raabin-WBC](datasets/raabin-wbc.md)：双标裁剪与两台显微镜原始视野 · 37,569 张 · raabindata.com
- [RV-PBS](datasets/rv-pbs.md)：独立列出的分类图及混合视野 · 902 张 · figshare.com
- [SegPC 2021](datasets/segpc-2021.md)：浆细胞分割，775 张输入视野 · 775 张 · kaggle.com
- [SN-AM](datasets/snam.md)：ALL 与 MM 染色归一化图 · 61 张 · cancerimagingarchive.net
- [SSLSeg](datasets/sslseg.md)：两组白细胞分割数据 · 400 张 · github.com
- [TXL-PBC](datasets/txl-pbc.md)：上游已加工 ｜ 混合血细胞检测，三类 · 1,260 张 · github.com
- [UNIVALI 2026](datasets/univali-2026.md)：上游已加工 ｜ 14 类白细胞，13,026 条多边形 · 11,651 张 · zenodo.org
- [Warty Pig](datasets/warty-pig.md)：上游已加工 ｜ 猪血原始视野，HF 分发版 · 285 张 · huggingface.co
- [WBC-Mor-VQA](datasets/wbc-mor-vqa.md)：另有跨划分引用 · 上游已加工 ｜ 英语与乌尔都语，107,912 条问答 · 10,256 张 · github.com
- [WBC Segmentation](datasets/wbc-segmentation.md)：白细胞核分割，367 对图 · 367 张 · github.com
- [WBCAtt Plus](datasets/wbcatt-plus.md)：跨划分重复 6 组 · 上游已加工 ｜ 5 类形态与像素标注 · 10,298 张 · github.com
- [WBCAtt](datasets/wbcatt.md)：跨划分重复 6 组 ｜ PBC 形态属性，10,298 条记录 · 10,298 条匹配 · github.com
- [WBCBench 2026](datasets/wbcbench2026.md)：访问受限 ｜ 13 类，493 个病例编号 · 101,716 张 · huggingface.co
