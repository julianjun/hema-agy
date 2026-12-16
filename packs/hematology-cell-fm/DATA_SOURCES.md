# 预训练与评测来源对照

按 DinoBloom 图 1 的 13 个来源及 RedDino §2 的全部引文整理。后者称 18 个训练库，实际列 17 个引用编号，不能推出一文一库。56,712 张原图、3,076,269 个分割细胞和 1,250,781 个图块分开计。来源、染色、相机、镜头、微米/像素、人数、类别、许可凡未列出均待核。引用清单不表示已经可用。

## BMC

DinoBloom · 171,373 个骨髓细胞，21 类。

原采集为 MLL 骨髓，945 名患者，Pappenheim 染色、40× 油镜，专家标注。原始来源为 TCIA。重打包的行数不能替代原始清单。 发布资料所列许可或限制为 TCIA 与 HF 卡均为 CC BY 4.0。

[出处](https://huggingface.co/datasets/ekim15/bone_marrow_cell_dataset)

## AML Hehr

DinoBloom · 患者级任务。§2 记 189 人、81,214 张，§3 记 242 人、101,949 张。

MLL 2009–2020 年外周血涂片，Metafer 自动找细胞，TCIA 按 WHO 遗传异常定义四类 AML 与供者对照。需区分训练部分与全体，不能把两个计数相加。 发布资料所列许可或限制为 CC BY 4.0 · 按 TCIA 要求引用。

[出处](https://doi.org/10.7937/6PPE-4020)

## INT

DinoBloom · 原文当时为内部库，41,906 张。

未确认公开版本，排除出可用清单。

[出处](https://papers.miccai.org/miccai-2024/230-Paper3584.html)

## AML Matek

DinoBloom · 外周血，18,365 张，15 类。

慕尼黑大学医院，100 名 AML 和 100 名非血液肿瘤对照。Precipoint M8、100× 油镜。TCIA 说明部分图另做重复标注。 发布资料所列许可或限制为 CC BY 3.0 · 按 TCIA 引用要求。

[出处](https://doi.org/10.7937/tcia.2019.36f5o9ld)

## Acevedo

DinoBloom · 预训练排除，评测使用。17,092 张。

巴塞罗那 Hospital Clínic。May-Grünwald-Giemsa 染色，CellaVision DM96 采集，临床病理专家标类。未证实每图独立双标。发布目录 8 组、论文写 11 类、代码仓库列 10 类，须对照标签映射。 发布资料所列许可或限制为 CC BY 4.0。

[出处](https://pmc.ncbi.nlm.nih.gov/articles/PMC7182702/)

## Raabin-WBC

两项均提及 · RedDino [16]。DinoBloom 用 10,175 张、5 类。

伊朗 4 个实验室，72 张正常外周血片和 1 份 CML 阳性样本，Giemsa 染色。Olympus CX18 与 Zeiss，100×，手机成像。大部分细胞有两人判读，分割掩膜由专家制作。多版本间重叠待核。 发布资料所列许可或限制为 原站条款待核，论文开放不等于数据可转发。

[出处](https://www.nature.com/articles/s41598-021-04426-x)

## NuClick

DinoBloom · 4 类，合成重叠场景，不能视作独立自然外测。

Warwick TIA。论文 Cell dataset 段说明从约 11,000 个已分割的白细胞合成接触场景。 发布资料所列许可或限制为 原包再使用许可待核。

[出处](https://arxiv.org/abs/2005.14511)

## Visayan Warty Pig

DinoBloom · 动物来源，原文含增强样本。

Alipo-on 等发布幼年维萨亚疣猪血涂片。 发布资料所列许可或限制为 CC BY 4.0。

[出处](https://doi.org/10.21227/3qsb-d447)

## LISC

两项均提及 · RedDino [23]。DinoBloom 把增强计入 2,263 张。

Rezatofighi 与 Soltanian-Zadeh 的五类识别研究。 发布资料所列许可或限制为 镜像与原作者的许可范围待核。

[出处](https://doi.org/10.1016/j.compmedimag.2011.01.003)

## Chula

DinoBloom 用于训练，RedDino [21] 用于评估。

按原文，706 张分割原图与 20,875 张、12 类单细胞样本是不同单位，逐图对应待核。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## SSLSeg

DinoBloom · 两来源，文中用 300 张。

Zheng 等，Micron 2018。300 张来自江西特康，100 张来自 CellaVision 博客。README 明确轮廓由领域专家手工绘制。发布清单的数量与论文子集不同。 发布资料所列许可或限制为 数据许可待核，需按 README 致谢。

[出处](https://doi.org/10.1016/j.micron.2018.01.010)

## BCCD

两项均提及 · RedDino [26]。DinoBloom 记 364 张，检测框。

Shenggan 的公开仓库说明原图和标注来自 cosmicad 与 akshaylamba。医院、采集仪器和复核人员未核明。 发布资料所列许可或限制为 仓库 MIT，转用前核上游图像条款。

[出处](https://github.com/cosmicad/dataset)

## Aslan

DinoBloom · 100 张明场图像，血细胞检测。

Aslan 的明场显微血涂片数据。作者发布图像、框和引用说明，标注人资质及独立复核待核。 发布资料所列许可或限制为 仓库 MIT。

[出处](https://doi.org/10.57967/hf/10256)

## 纳米晶金刚石血液相容性

RedDino [1] · Bridge of Knowledge 开放数据。

原图与本任务的标签关系待核。

[出处](https://mostwiedzy.pl/en/open-research-data/hemocompatibility-of-nanocrystalline-diamond-layers,202109101719035242391-0)

## MIMM_SBILab

RedDino [2] · TCIA，文中注明包含白细胞图像。

核对具体发布版。

[出处](https://www.cancerimagingarchive.net/collection/mimm_sbilab/)

## SN-AM

RedDino [3] · 骨髓，B-ALL 与骨髓瘤。

Gupta 团队，TCIA。B-ALL 与骨髓瘤骨髓涂片，Jenner-Giemsa，Nikon Eclipse-200，1000×。 发布资料所列许可或限制为 CC BY 3.0 · 按 TCIA 要求引用。

[出处](https://doi.org/10.7937/tcia.2019.of2w8lxr)

## Arshad 等

RedDino [4] · 薄血涂片疟原虫生命周期分类。

2021，引用题名未指明作者实际使用子集。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## Chen 等

RedDino [6] · 白细胞分类。

2022，需核上游原库与重复来源。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## Delgado-Ortet · Dataset B

RedDino [10] · 5 名疟疾患者，331 张，MGG 染色。

Mendeley Data v1。

[出处](https://data.mendeley.com/datasets/2v6h4j48cx/1)

## ALL-IDB

RedDino [17] · 急性淋巴细胞白血病。

Labati 等，2011。所用子集待核。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## MP-IDB

RedDino [18] · 疟原虫图像。

Loddo 等，2019。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## Madhloom 等

RedDino [19] · 外周血急性白血病原始细胞分割。

2015，需核对具体发布版。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## RedTell 与 DSE

RedDino [20] · 训练和评测共引，评测部分为 5,659 张、8 类。

Makhro 等，2023。是否为完全独立的发布子集仍未证实。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## APL–AML

RedDino [27] · Sidhom 等，APL 与其他 AML。

Johns Hopkins Hospital。Figshare 说明 APL 和其他 AML 的遗传学及临床入组依据，并区分 discovery 和 validation 队列。 发布资料所列许可或限制为 CC0。

[出处](https://doi.org/10.6084/m9.figshare.14294675.v1)

## Sultani 等

RedDino [29] · 低成本疟疾检测。

2022，需核与 [4] 的同源性。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## ThalassemiaPBS

RedDino [30] · 地中海贫血相关外周血涂片。

Tyas 等，Mendeley Data v1。

[出处](https://data.mendeley.com/datasets/gd9ysj73jd/1)

## Vogelbacher 等

RedDino [31] · 禽类全片检测与计数。

2024，不能作人类独立外测。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## Elsafty

RedDino [13] · 四个来源，约 24 万张分类图，9 类。

发布论文题名注明 25 张人工涂片，不能按细胞数推算独立人数。

[出处](https://doi.org/10.1038/s41597-024-03570-z)
