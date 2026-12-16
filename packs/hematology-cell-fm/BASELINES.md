# 两个 baseline 的阅读要点（待 Codex 读原文逐条核实）

> 以下只列已从公开页面核实的事实，以及**值得做小实验检验的问题**。不是结论，不要直接引用。
> 每条“值得检验”都可以作为探索实验的靶子（见 explore 技能），也可以写进 research/lit/DOUBTS.md。

## DinoBloom（MICCAI 2024）
- 出处：arXiv 2404.05022；MICCAI 2024 论文集（papers.miccai.org/miccai-2024/paper/3584_paper.pdf）；代码 github.com/marrlab/DinoBloom。
- 已核实：基于定制的 DINOv2 自监督训练；汇集 13 个公开的外周血与骨髓涂片数据集，约 38 万张白细胞图像；
  S / B / L / G 四个规模；评测包括线性探针、kNN 细胞分类，以及弱监督多示例学习做 AML 亚型分类；含一个域偏移较大的外部数据集。
- 值得检验（未验证）：
  1. 预训练用了哪些公开数据集，评测集是否与预训练数据同源或重叠（pitfall.pretraining-test-overlap）。
  2. 不同数据集的染色、显微镜、相机、放大倍数差异，是否在表征里留下了可读出的来源指纹（lens.stain-scanner-signature）。
  3. 线性探针与 kNN 的结论在“留一数据集”划分下是否依然成立（lens.leave-one-domain-out）。
  4. 成熟阶段连续变化的类别之间，错误是否集中在相邻阶段（lens.maturation-continuum）。

## RedDino（MICCAI 2025）
- 出处：arXiv 2508.08180；MICCAI 2025 论文集（papers.miccai.org/miccai-2025/paper/4083_paper.pdf）；代码 github.com/Snarci/RedDino。
- 已核实：基于 DINOv2，面向红细胞；约 125 万张来自多种采集方式和来源的红细胞图像；以线性探针和最近邻评估形态分类。
  公开审稿意见提到“没有提出新的训练策略”。
- 值得检验（未验证）：
  1. 原文对 DINOv2 训练组件做了哪些调整（据先前检索，可能报告局部裁剪对效果不利），原因是否与单细胞图像的尺度和背景有关（lens.single-cell-crop-context）。
  2. 红细胞与白细胞的两个模型在同一批涂片上的表征是否都带有来源指纹：两代、两类细胞的模型同向出现，才是系统性问题（protocol.two-baseline-replication）。

## 两个 baseline 合起来看
- 2024 → 2025 一年间，两者都沿用 DINOv2 框架、都以线性探针和 kNN 评测。按 lens.error-overlap 比较“两代都错的样本”最可能挖出没被解决的问题。
- 两者都强调泛化，但评测数据的来源构成需要逐一列表核对。
