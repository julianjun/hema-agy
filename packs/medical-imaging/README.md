# 领域包：医学影像（通用）

医学影像课题共用的内容：采集协议指纹、按临床代价看错误、报告抽取标签的陷阱，以及临床出处类型。
装入：`rh pack apply medical-imaging`。

> 现状说明：部分医学示例仍写在通用技能里（如 idea-gate 的 `references/medical_novelty.md`、
> diagnose-failures 的切片指南“医学影像特有”一节、文献分类字段 med-algo / med-domain）。
> 迁移到本包的工作列在 docs/CODEX_TODO.md，迁移前它们照常可用。

本包 docs 提供医学新颖性、失败切片、探针、损失、配置核对和假设审查的补充材料。患者和涂片分组优先于图像级划分，医学原始数据不外发。示例不代表本课题已有结果。
