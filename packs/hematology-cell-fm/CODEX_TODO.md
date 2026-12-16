# 当前课题专用待办（给 Codex）

> 通用插件的待办见仓库 docs/CODEX_TODO.md。本文件只放与这个血细胞课题有关的苦力活。

1. **装包与迁移**：在真实课题目录运行 `rh pack apply medical-imaging && rh pack apply hematology-cell-fm`；
   把真实课题已有的记录、实验迁入新的研究漏斗（发现 F、痛点 PAIN），不要删除旧记录。
2. **请研究员确认硬约束**：用 `rh constraint add` 记录导师要求（课题围绕血细胞）、算力上限、数据使用限制。
   **只记录研究员亲口说过的话**，记完提醒研究员在看板核对。
3. **读两篇 baseline 原文与代码**：逐条核实 BASELINES.md 的“值得检验”，把核实结果写进文献库（`rh lit deepen`），
   把未检验前提写进 untested_premise 字段，使其出现在 research/lit/DOUBTS.md。
4. **核实 CLINICAL_SOURCES.md**：找到每份资料的官方出处，补版本与链接。
5. **列出公开数据集清单**：两篇 baseline 用到的所有公开数据集，逐个记录来源机构、染色方式、显微镜与相机、放大倍数、
   像素尺寸、类别定义、个体数量、许可证。这张表是来源指纹、尺度、泄漏三个镜头的基础。
6. **第一轮探索准备**：按 explore 技能生成候选实验清单（不少于 20 个、覆盖不少于 4 个镜头家族），交研究员批准后再跑。
7. **领域镜头补充**：外部检索血细胞形态学 AI 的已知失败模式（综述、竞赛报告、外部验证研究），
   补进本包 `playbook/`（`rh playbook add --scope project`），标明来源。
