---
name: collision-rescue
description: Handle an idea collision (a published or arXiv paper looks like our idea) with evidence instead of panic — verify the paper, build an evidence-backed coverage matrix of our claims vs. theirs, then pick a rescue path (deeper mechanism, uncovered failure slice, setting shift, their method as the new baseline) or ABANDON with the equivalent paper cited. Use when lit search or a reviewer says "this has been done", or before declaring an idea dead.
---

# collision-rescue：撞车不等于死刑，凭证据判断

> 多数“有人做过了”是错觉：标题像，前提、机制、设定或失败场景不同。
> 少数是真的撞车——这时越早承认越好。本 Skill 让两种情况都有证据可查。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 1. 先核验，再读原文

```bash
rh lit verify --title "<疑似撞车论文标题>"         # unverified 的“撞车”直接作废
rh cards add --from L00x:N --link                  # 建方法卡，按卡片字段读原文
```

读原文时只回答：**它打破的前提是什么？机制是什么？在什么设定和数据上？解决了哪类失败？**
只读摘要不能下“撞车”结论。arXiv 未发表的工作也算竞争，但不构成 ABANDON 的“已发表等价工作”。

## 2. 覆盖矩阵（每个判断都要有证据）

把我们的主张拆成 4–7 列（每列是一个可以单独成立的主张），列出最近的 2–5 篇工作，写成 JSON：

```json
{"title": "I001 撞车分析",
 "columns": ["被打破的前提", "核心机制", "3D 多中心设定", "小病灶失败切片", "可迁移洞察"],
 "rows": [
  {"name": "I001（我们）", "ours": true,
   "cells": {"被打破的前提": "yes", "核心机制": "yes", "3D 多中心设定": "yes", "小病灶失败切片": "yes", "可迁移洞察": "yes"}},
  {"name": "Smith et al., CVPR 2025", "ref": "CARD:smith2025",
   "cells": {"核心机制": {"v": "partial", "evidence": "Sec 3.2：对所有像素保留高分辨率分支，非按尺度选择"},
             "3D 多中心设定": {"v": "no", "evidence": "Sec 4.1：仅 2D 自然图像"}}}
 ]}
```

```bash
python3 "$SKILL_DIR/scripts/coverage_matrix.py" research/ideas/I001_collision.json \
  --out research/ideas/I001_collision.md --strict
```

（`$SKILL_DIR` = 本 SKILL.md 所在目录。）脚本输出风险等级：

| 风险 | 含义 | 下一步 |
|---|---|---|
| 🔴 高 | 有一篇工作覆盖我们全部主张 | 逐字核对；确为等价 → ABANDON（引用它）；否则把它当新 Baseline |
| 🟠 中 | 每个主张都被某篇覆盖，没有单篇全覆盖 | 重新表述：贡献在于因果链/组合的必要性，需实验证明 |
| 🟢 低 | 存在独有主张 | 在论文中正面比较部分重叠的工作，继续推进 |

`--strict` 下任何“没有证据的判断”都会报错：没证据的“已做过”最容易误杀好 Idea。
请 Astra 只读核对矩阵（`rh handoff codex --about I001 --goal "复核对照矩阵，区分相似和等价"`），
重点查：有没有把“相近”判成“相同”，或者漏掉了真正等价的工作。

## 3. 救援路线（按推荐顺序）

1. **把撞车方法当新 Baseline**（最强）：复现它（`baseline-audit`），在它上面做切片诊断（`diagnose-failures`）。
   它解决不了的系统性失败，就是你的新起点——而且审稿人无法再说“没和 X 比”。
2. **更深的机制**：对方给出了做法，没解释为什么有效 / 何时失效。用探针证明机制，并给出失效条件。
3. **未覆盖的失败切片**：对方的评测没覆盖你诊断出的切片（小病灶、特定厂商、低剂量…），且在该切片上仍然失败。
4. **设定迁移**：2D→3D、单中心→多中心、自然图像→医学影像——**只有当迁移暴露了新的问题**才算贡献；
   单纯“首次用于医学影像”是套壳。
5. **贡献类型转换**：诊断性发现本身扎实时，可以写成分析/基准类论文。

## 4. 记录与决策

```bash
rh idea set I001 --add nearest_work=CARD:smith2025 --log "撞车分析：风险 中；独有主张：…；救援路线：1"
rh decide new --title "I001 撞车后的去向" --question "…" --option "救援路线1" --option "救援路线2" \
  --option ABANDON --recommend "救援路线1" --related I001
```

人类拍板后：
- 救援 → 新的 H/实验串在 I001 之后，或新建 I002（`--grounded-by` 指向新的证据）；
- ABANDON → `rh idea set I001 --verdict ABANDON --status abandoned --field equivalent_work="<标题, 出处 年份>"`。

## 完成标准

- [ ] 撞车论文已核验、已建方法卡
- [ ] 覆盖矩阵 `--strict` 通过（每个判断有证据），并经 Astra 核对
- [ ] 去向由人类决策 D 记录；ABANDON 引用了已核验的等价工作
