# 数据集笔记

2026-12-17 按原始下载版本整理了 **48 个来源**。在看板「数据集」点开名称可看资料和样图，并由研究员记录适用性判断。文字公开，医学样图和逐条清单仅限本机。判断单独保存在 `_verdicts.json`。

## 2026-12-18 新增发布版本

[给研究员和 Gemini 的完整手册](_Hematology_reference.md) · [配套 JSON](_Hematology_reference.json)。共 56 个来源或版本。原有 48 项的历史统计继续保留在下文。新包不在前两轮实验内。看板「数据集」可查取景、原码、核与胞质关系、作者用法，筛选语义、实例、对象轮廓或红细胞与血小板像素。筛选只是按原始层查找，人工判断另存。

| 新增版本 | 实物与注意事项 |
|---|---|
| [Elsafty](elsafty-rbc.md) | 51 包已核验。25 人、47,363 个视野、1,003,813 对分割窗，九分类去重后 240,469 张。见[协议复核](_PROTOCOL_REVIEW.md)。 |
| [erythrocytesIDB](erythrocytesidb.md) | 1、2、3 三部分。IDB2 总掩膜和形态层分开，宽高各为原图四分之一。 |
| [ALL-IDB1 分割](all-idb1-seg.md) | 106 幅大图及 128² 小块。原分层附件及红、绿、蓝三色语义图，蓝色用 101 张血小板层核实。 |
| [AneRBC](anerbc.md) | 1,000 幅视野及 12,000 个图块。黑色是前景，CBC 重复和母图重复分别审计。 |
| [MD-2019](md-2019.md) | 暗染目标混合前景，加带类中心点。 |
| [MP-IDB](mp-idb-yolo.md) | 疟原虫相关对象多边形，不是全体宿主细胞。 |
| [B-ALL](ball-seg.md) | HSV 阈值去背景，流式判型并不意味着专家勾边。 |
| [MM-MCD](mm-mcd.md) | 两包 2,840 张，包含 BM-Cells49 全部 2,466 种像素。 |

## R001 与 R002 的实际用法

两轮涉及 23 个库，按用途、倍率和设备拆成 33 个输入版本。看板「实验数据核对」可按实验号或库名查，也能分别看源训练图与目标测试图。旧版「数据集」仍展示全部来源。图只留在本机 `runs/_samples/<库名>/atlas/`，记录行号从 0 开始。

- **分类**用发布的单细胞图，或在 CytologIA、LeukemiaAttri 用真值框向四周各扩 16 个原图像素，裁到图内，直接缩成 224×224。分数以已知位置为前提。CytologIA 全量测试 22,689 框，Ra → Cyto 只测其中 6,511 个共同五类框。Ra 的 TestB 只比两类。设备专项保留 14 类。五类与完整原标签不可混算。
- **分割**用整张发布图。图像用双三次、掩膜用最近邻缩放为 512×512，再按模型缩为 448 或保留 512，另有 224 对照。固定方形缩放不会统一物理尺度。三类只在 WB、RG、D1、D2 间互测，共 12 个方向。二类将核与胞质合并，只在上述四个版本与 Nu、KRD 之间双向测，共 16 个方向。Nu 和 KRD 没有相互迁移。BM49、BBBC 仅库内。WB 的六类组件也仅库内。
- **续训**共 13 个来源、100,023 张。Nu、D1、KRD 来自分割训练侧，缩至 224 后取随机视图，未用其真值做监督。猪血等整幅视野与单细胞共池，M1 的供体先按其他来源等概率选，再在库内抽。跨域零样本只指下游头未拿目标标注拟合，不保证编码器没见过目标来源。开发验证用 BMC、Ace、KU、WB 和 D2 的独立留出，D2 的 21 张取自训练侧。
- **独立性**按分类清单的原图像素哈希或设备视野号、分割缓存的 512×512 RGB 像素 SHA-256 核对，表中各方向的源训练与目标留出未发现相同键。Ace 五类与 WB 的 10,292 条分组逐项一致。RG 分割训练、测试分别有 738/739、184/188 个文件名与 Ra 分类训练、TestA 一致（忽略扩展名），未见跨侧同名。不同任务的样本数不能相加当作独立证据。以上核对不能排除近重复和同患者不同图。
- **证据**见 [R001 处理说明](../../exp/R001/README.md)、[R002 训练池](../../exp/R002/pool.py)、[评测](../../exp/R002/exam.py)、[看板汇总脚本](../../exp/R002/atlas.py) 和 [汇总数据](../../lab/dashboard/static/atlas.json)。在仓库根目录使用 DL 环境运行 `python exp/R002/atlas.py --refresh` 可从原包与既有运行清单重建本机预览和统计，无需模型。九模型表读取 `runs/R002/E4/20261218-110308-verified/`，四个旧模型的既有任务沿用 R001。此快照不自动覆盖后续轮次。

### 分割测试图的标注范围

按 512×512 真值逐图统计，合并核与胞质，WB 的空泡并入胞质，红细胞和血小板归背景。前景占比为中位数及第 10–90 百分位。触边指前景碰到画面边缘。多块指至少两块各有 256 个像素的八连通前景，不能当作细胞个数。标注范围、目标尺度和裁图方式都能影响这些数字，不能靠它们判定边界画得准不准。

| 版本 | 训练 / 测试 | 测试常见原尺寸 | 前景占比 | 触边 | 多块 | 空掩膜 |
|---|---:|---:|---:|---:|---:|---:|
| [WB](wbcatt-plus.md) | 6,165 / 3,099 | 360×360 | 11.54%（7.4–16.62%） | 99 | 112 | 0 |
| [RG](raabin-wbc.md) | 739 / 188 | 575×575 | 16.64%（8.96–24.8%） | 0 | 0 | 0 |
| [D1](sslseg.md) | 210 / 90 | 120×120 | 30.57%（18.43–41.56%） | 0 | 0 | 0 |
| [D2](sslseg.md) | 70 / 30 | 300×300 | 20.85%（14.71–30.42%） | 0 | 0 | 0 |
| [Nu](nuclick-wbc.md) | 1,213 / 250 | 512×512 | 24.28%（12.07–34.52%） | 205 | 121 | 0 |
| [KRD](krd-wbc.md) | 420 / 180 | 512×512 | 4.67%（2.93–8.21%） | 0 | 0 | 0 |
| [BM49](bm-cells49.md) | 1,956 / 510 | 2736×1824 | 9.38%（2.81–24.72%） | 239 | 475 | 1 |
| [BBBC](bbbc041seg.md) | 930 / 398 | 1600×1200 | 28.77%（16.75–44.55%） | 395 | 398 | 0 |

## 如何读原有 48 项的数字

- 入口为服务器 `/public/home/jjhe/dataset`。读取原始 ZIP、RAR、官方文件清单、分片或下载时附带的标注。未使用本地二次制备的裁剪库、预训练合集、特征、伪标签及旧实验划分。共享目录中的下载索引只用于追溯来源。
- 每张卡片写明本次纳入的分支。发布者分发的重打包、缩放、裁剪及标注扩展保留版本说明。原图、掩膜、同一细胞不同焦面和标注引用分别计量。**不可把各行相加当作独立细胞数、患者数或可训练规模。**
- 47 个来源有本机预览，其中两份标注扩展引用 Acevedo 原包。儿童骨髓全片仅登记可核实的标注。Haemorasis 查了原始回执和瓦片，未重新哈希整片。未下载新影像、重划数据或移除样本。
- 许可待核、独立分组未知、测试专用和预训练暴露风险分别处理。已下载不表示可任意再分发。未查到逐样本暴露记录时，不能声称某个模型从未见过该数据。
- [DinoBloom 论文第 3–5 页及表 2、3](https://arxiv.org/pdf/2404.05022) 与[作者仓库](https://github.com/marrlab/DinoBloom)提供了外测与预训练的背景。AML-Hehr、BMC、LISC 等存在版本或计数差异，见各卡片。外部数值不作为本地实验结论。

## 优先核查的跨划分重复

以下是同一来源内部、尺寸相同且解码后像素完全一致的组。按卡片统计共 799 组，包含与母库相连的标注记录。复用同一母图的卡片可能再次计数。样图 21 与 22 给出一组例子。原划分未改动，训练与留出不得使用同一样本。

| 来源 | 跨划分组数 | 涉及划分 |
|---|---:|---|
| [Blood5 2026](blood5-2026.md) | 447 | 测试与训练 447 组 |
| [BMCD-FGCD](bmcd-fgcd.md) | 134 | 测试与训练 134 组 |
| [Bio-Net](bio-net.md) | 133 | 测试与训练 133 组 |
| [CytologIA](cytologia.md) | 53 | 测试与训练 53 组 |
| [BloodMNIST](bloodmnist.md) | 9 | 测试与训练 5 组、测试与验证 1 组、训练与验证 3 组 |
| [C-NMC 2019](c-nmc-2019.md) | 6 | 初赛与训练 6 组 |
| [WBCAtt Plus](wbcatt-plus.md) | 6 | 测试与训练 4 组、测试与验证 2 组 |
| [WBCAtt](wbcatt.md) | 6 | 测试与训练 4 组、测试与验证 2 组 |
| [LeukemiaAttri](leukemiaattri.md) | 3 | 测试与训练 3 组 |
| [BMC](bmc.md) | 1 | 测试与训练 1 组 |
| [HemBLIP annotation CSV](hemblip-annotation-csv.md) | 1 | 测试与训练 1 组 |

另有 WBC-Mor-VQA 的训练和测试图像表共同引用 1,718 个 PBC 文件名。该数字仅反映文件名重合，单独保留。CytologIA 的划分来自比赛关联仓库恢复的原始名单。KU-Optofil 有 4 个包内文件名未连到患者表。

## 许可范围

有 23 个来源的数据许可或底层图像授权范围仍待核实。标记表明需要补证，不代表这些数据不可用。WBCBench 另有个人访问限制。

[ALLocate 2026 public subset](allocate-2026-public-subset.md)、[BBBC041Seg](bbbc041seg.md)、[Bio-Net](bio-net.md)、[BMCD-FGCD](bmcd-fgcd.md)、[cAItomorph](caitomorph.md)、[CytoData](cytodata.md)、[CytologIA](cytologia.md)、[Haemorasis](haemorasis.md)、[HemBLIP annotation CSV](hemblip-annotation-csv.md)、[HRLS](hrls.md)、[KU-Optofil PBC](ku-optofil-pbc.md)、[LeukemiaAttri](leukemiaattri.md)、[LISC](lisc.md)、[LZF5411 WBC Detection](lzf5411-wbc-detection.md)、[MDS-BM](mds-bm.md)、[Multi-focus WBC](multi-focus-wbc.md)、[NuClick-WBC](nuclick-wbc.md)、[Raabin Leukemia](raabin-leukemia.md)、[Raabin-WBC](raabin-wbc.md)、[RV-PBS](rv-pbs.md)、[SSLSeg](sslseg.md)、[WBC Segmentation](wbc-segmentation.md)、[WBCAtt Plus](wbcatt-plus.md)。

## 原有 48 项来源总览

| 数据集 | 本次清点 | 任务线索 | 版本 | 本机样图 |
|---|---:|---|---|---:|
| [Acevedo PBC](acevedo-pbc.md) | 17,092 张 | 细胞分类 | 下载原包 | 20 |
| [ALLocate 2026 public subset](allocate-2026-public-subset.md) | 20 张 | 三类目标检测 | 下载原包 | 20 |
| [AML-Hehr](aml-hehr.md) | 81,214 张 | 患者分型 | 下载原包 | 20 |
| [AML-Matek](aml-matek.md) | 18,365 张 | 细胞形态分类 | 下载原包 | 20 |
| [APL-AML](apl-aml.md) | 25,714 张 | 患者分型 | 下载原包 | 20 |
| [Aslan BCDD](aslan-bcdd.md) | 100 张 | 目标检测 | 下载原包 | 20 |
| [BBBC041Seg](bbbc041seg.md) | 1,328 张 | 细胞分割 | 下载原包 | 20 |
| [BCCD](bccd.md) | 364 张 | 三类目标检测 | 下载原包 | 20 |
| [Bio-Net](bio-net.md) | 7,561 张 | 细胞分类、目标检测 | 下载原包 | 22 |
| [Blood5 2026](blood5-2026.md) | 25,872 张 | 细胞分类 | 上游已加工 | 22 |
| [BloodMNIST](bloodmnist.md) | 17,092 张 | 低分辨率分类 | 上游已加工 | 22 |
| [BM-Cells49](bm-cells49.md) | 2,466 张 | 实例分割、检测 | 下载原包 | 20 |
| [BMC](bmc.md) | 171,374 张 | 骨髓分类 | 上游已加工 | 24 |
| [BMCD-FGCD](bmcd-fgcd.md) | 92,335 张 | 细粒度分类 | 下载原包 | 22 |
| [BoneMarrowWSI Pediatric 2026 v6](bonemarrowwsi-pediatric-2026-v6.md) | 114 份标注 | 切片标注索引 | 仅清单和标注 | 0 |
| [C-NMC 2019](c-nmc-2019.md) | 15,114 张 | 白血病细胞分类 | 下载原包 | 22 |
| [cAItomorph](caitomorph.md) | 201,560 张 | 患者级外测 | 下载原包 | 20 |
| [CytoData](cytodata.md) | 558,762 张 | 形态分类、无标签数据盘点 | 下载原包 | 20 |
| [CytologIA](cytologia.md) | 69,168 张 | 检测、框内细胞分类 | 下载原包 | 22 |
| [Haemorasis](haemorasis.md) | 353 张切片 | 切片级数据盘点 | 原片抽查 | 20 |
| [HemBLIP annotation CSV](hemblip-annotation-csv.md) | 7,037 条匹配 | 图文配对、问答 | 原始标注接母图 | 22 |
| [HRLS](hrls.md) | 16,027 张 | 正常与病理形态分类 | 下载原包 | 20 |
| [KRD-WBC](krd-wbc.md) | 600 张 | 细胞分类、分割 | 下载原包 | 22 |
| [KU-Optofil PBC](ku-optofil-pbc.md) | 31,488 张 | 患者隔离的细胞分类 | 下载原包 | 20 |
| [LeukemiaAttri](leukemiaattri.md) | 25,780 张 | 目标检测、形态属性 | 下载原包 | 22 |
| [LISC](lisc.md) | 257 张 | 细胞分类 | 上游已加工 | 20 |
| [LLC 2024 v2](llc-2024-v2.md) | 17,826 张 | 目录码分类 | 下载原包 | 20 |
| [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | 4,983 张 | 白细胞检测 | 上游已加工 | 20 |
| [MDS-BM](mds-bm.md) | 25,009 张 | 骨髓形态分类 | 下载原包 | 20 |
| [MLL23](mll23.md) | 41,621 张 | 细胞分类 | 下载原包 | 20 |
| [Multi-focus WBC](multi-focus-wbc.md) | 349,570 张 | 多焦面分类、定位 | 下载原包 | 20 |
| [Neutrophil Abnormalities Barrera 2024](neutrophil-abnormalities-barrera-2024.md) | 5,605 张 | 中性粒细胞异常分类 | 下载原包 | 20 |
| [NuClick-WBC](nuclick-wbc.md) | 1,470 张 | 交互式分割 | 下载原包 | 20 |
| [PCMMD](pcmmd.md) | 4,402 张 | 浆细胞检测、分割 | 下载原包 | 20 |
| [Raabin Leukemia](raabin-leukemia.md) | 12,549 张 | 疾病来源分类 | 下载原包 | 20 |
| [Raabin-WBC](raabin-wbc.md) | 37,569 张 | 细胞分类、视野检测 | 下载原包 | 20 |
| [RV-PBS](rv-pbs.md) | 902 张 | 形态分类、混合场景核查 | 下载原包 | 20 |
| [SegPC 2021](segpc-2021.md) | 775 张 | 实例分割 | 下载原包 | 20 |
| [SN-AM](snam.md) | 61 张 | 染色归一化 | 下载原包 | 20 |
| [SSLSeg](sslseg.md) | 400 张 | 白细胞分割、分类 | 下载原包 | 20 |
| [TXL-PBC](txl-pbc.md) | 1,260 张 | 目标检测 | 上游已加工 | 20 |
| [UNIVALI 2026](univali-2026.md) | 11,651 张 | 实例分割 | 上游已加工 | 20 |
| [Warty Pig](warty-pig.md) | 285 张 | 跨物种视野盘点 | 上游已加工 | 20 |
| [WBC Segmentation](wbc-segmentation.md) | 367 张 | 细胞核分割 | 下载原包 | 20 |
| [WBC-Mor-VQA](wbc-mor-vqa.md) | 10,256 张 | 视觉问答 | 上游已加工 | 20 |
| [WBCAtt](wbcatt.md) | 10,298 条匹配 | 细胞属性分类 | 原始标注接母图 | 22 |
| [WBCAtt Plus](wbcatt-plus.md) | 10,298 张 | 细胞属性、像素分割 | 上游已加工 | 22 |
| [WBCBench 2026](wbcbench2026.md) | 101,716 张 | 分类、退化配对 | 下载原包 | 24 |

## 原有 48 项跨库像素重合

数值是两份清单中共有的不同像素内容数。包含标注扩展连接到的母图。图像改过尺寸、压缩、染色或裁剪后可能无法匹配。表中没有列出某一对，不表示来源独立。

| 来源一 | 来源二 | 共有像素内容数 |
|---|---|---:|
| [Acevedo PBC](acevedo-pbc.md) | [WBCAtt](wbcatt.md) | 10,284 |
| [Acevedo PBC](acevedo-pbc.md) | [HemBLIP annotation CSV](hemblip-annotation-csv.md) | 7,032 |
| [HemBLIP annotation CSV](hemblip-annotation-csv.md) | [WBCAtt](wbcatt.md) | 7,032 |
| [Acevedo PBC](acevedo-pbc.md) | [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | 2,519 |
| [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | [WBCAtt](wbcatt.md) | 2,519 |
| [HemBLIP annotation CSV](hemblip-annotation-csv.md) | [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | 1,750 |
| [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | [Raabin-WBC](raabin-wbc.md) | 1,500 |
| [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | [TXL-PBC](txl-pbc.md) | 733 |
| [Acevedo PBC](acevedo-pbc.md) | [TXL-PBC](txl-pbc.md) | 500 |
| [TXL-PBC](txl-pbc.md) | [WBCAtt](wbcatt.md) | 500 |
| [Raabin-WBC](raabin-wbc.md) | [TXL-PBC](txl-pbc.md) | 500 |
| [BCCD](bccd.md) | [WBC Segmentation](wbc-segmentation.md) | 364 |
| [HemBLIP annotation CSV](hemblip-annotation-csv.md) | [TXL-PBC](txl-pbc.md) | 343 |
| [BCCD](bccd.md) | [TXL-PBC](txl-pbc.md) | 160 |
| [TXL-PBC](txl-pbc.md) | [WBC Segmentation](wbc-segmentation.md) | 160 |
| [Aslan BCDD](aslan-bcdd.md) | [TXL-PBC](txl-pbc.md) | 100 |
| [Acevedo PBC](acevedo-pbc.md) | [Neutrophil Abnormalities Barrera 2024](neutrophil-abnormalities-barrera-2024.md) | 33 |
| [Neutrophil Abnormalities Barrera 2024](neutrophil-abnormalities-barrera-2024.md) | [WBCAtt](wbcatt.md) | 33 |
| [HemBLIP annotation CSV](hemblip-annotation-csv.md) | [Neutrophil Abnormalities Barrera 2024](neutrophil-abnormalities-barrera-2024.md) | 28 |
| [LZF5411 WBC Detection](lzf5411-wbc-detection.md) | [Neutrophil Abnormalities Barrera 2024](neutrophil-abnormalities-barrera-2024.md) | 8 |
| [Neutrophil Abnormalities Barrera 2024](neutrophil-abnormalities-barrera-2024.md) | [TXL-PBC](txl-pbc.md) | 2 |
| [SegPC 2021](segpc-2021.md) | [SN-AM](snam.md) | 1 |

## 本机核对方法

除全切片外，原图按宽高和三通道解码像素的 SHA-256 比较。每种内容取一个代表，灰度缩至 9 × 8 后比较相邻亮度得到 64 位指纹，汉明距离不超过 3 只列为近似候选。C-NMC 背景相似时，该方法可产生大量误报。全切片的抽查方法见 Haemorasis 卡片。

每个来源的本地 `runs/_dedup/<名称>/pixels.tsv` 依次为行号、源文件、包内位置、划分、标签、宽、高、像素哈希、亮度指纹。完全重复在 `exact.json`，跨划分组在 `cross-partition.json`，候选对在 `near.tsv`。逐图记录、样图和脚本保存在服务器，不随笔记公开。患者与病例身份不写入公开表。
