# 领域包：血细胞形态学 × 基础模型

这是**当前真实课题专用**的领域包。插件的通用部分（`rh/`、`skills/`、`playbook/`、`docs/`、`config/`）不含任何血细胞内容，
所有领域内容都在这里。

## 装进课题

```bash
rh pack apply medical-imaging
rh pack apply hematology-cell-fm
```

装入后：
- `playbook/` 里的领域镜头、陷阱、修复复制到课题的 `research/playbook/`（`rh playbook list` 可见，标 ★）。
- 领域期刊加入课题的 `research/lit/venue_policy.json`：旗舰期刊进白名单（作为**痛点证据**自动保留），
  专业期刊进 solid 档。**它们不会进入方法借鉴白名单**：方法只从顶会顶刊借（docs/DESIGN_SOUL.md ⑦）。
- 权威指南与报告写入网页调研包的“本课题领域出处”一节，只用于痛点、场景与数据事实。
- 本目录的 README、BASELINES、CLINICAL_SOURCES、CODEX_TODO 复制到课题的 `research/packs/hematology-cell-fm/`。

## 做成通用插件时

直接删除整个 `packs/hematology-cell-fm/` 目录即可。已装过本包的课题不受影响（内容已复制进课题）。
`tests/test_soul.py` 会用 `pack.json` 里的 `leak_terms` 扫描通用部分，确保没有领域词泄漏。
