# 两项基线的证据边界

原文及作者公开实现核对。取用公开权重做外测时，预训练、模型选型、下游训练和最终测试的接触必须分开核查。

## DinoBloom · MICCAI 2024

Acevedo 未参与自监督预训练。下游分类在这个库内做五折，仍然用了目标库的标注。

图 1、§2–3、表 2–3。BMC 与 AML Hehr 另作 80/20 划分，后者以患者为单位。单细胞分类与患者分型分别看。

[出处](https://papers.miccai.org/miccai-2024/230-Paper3584.html)

## 看代码时容易混淆的地方

作者评测脚本按标签分层划五折。不能据此断言每折按患者隔离，也不能用它回答固定源域分类头能否直接迁移。

DinoBloom 版本 6c5e86d，general_patch_eval.py 第 148–166、230–247 行。论文去掉全局与局部裁剪间的损失，见 custom.yaml 第 85 行和 ssl_meta_arch.py 第 348 行。

[出处](https://github.com/marrlab/DinoBloom/blob/6c5e86de45a1c40649b61ed0b8b6d50afa363bfc/dinov2/eval/general_patch_eval.py#L148-L166)

## RedDino · MICCAI 2025

Elsafty 用一个来源训练分类头，换其余来源测试。开发阶段用过来源 1 到 2 选配置。Chula 与 DSE 各自在库内做五折。

§2.1–2.2、§3、图 2、表 1–2。正文说四来源轮换，表 1 标题又写五折，折的具体组织待核。该方法面向红细胞，放到白细胞上属于迁移。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## 局部裁剪到底参与了吗

公开的小模型配置把局部裁剪数设为 1，但损失分支要求大于 1。单看配置容易误判。

RedDino 版本 65d1380，部署配置 1_gpu/s.yaml 第 49、71、115 行另见 KoLeo 权重为零、Sinkhorn-Knopp 居中。五折脚本 general_fixed_split_patch_eval_no_save_kfold.py 第 303–308 行使用训练折拟合。公开代码不能替代原跑次日志。

[出处](https://github.com/Snarci/RedDino/blob/65d138039af323c23b4966caa322e0f00317861b/train/dinov2/train/ssl_meta_arch.py#L388)

## 哪些重叠还不清楚

两篇都涉及 Raabin、LISC、BCCD 等来源。RedDino 训练和 DSE 测试同时引文献 [20]，文件有无交集仍待核。

同名不等于同一张图。未列名也不能证明没有间接接触。应比对版本、原图、涂片及患者，无法落实时分开报告。

[出处](https://papers.miccai.org/miccai-2025/0758-Paper4083.html)

## 待验证 · DinoBloom

未检验的是，源库拟合的固定分类头在没有目标标签且患者、涂片和图像均独立的来源上，能否保留库内相对优势。来源可读性、相邻成熟阶段的错误及实际影响需要分开测。

## 待验证 · RedDino

图块、裁剪和正则化的表现能否跨来源复现，收益来自细胞形态还是背景与尺度尚待区分。DSE 与预训练清单共引 [20]，具体图像是否独立未证实。
