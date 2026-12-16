---
name: idea-gate
description: Turn supported hypotheses into 1–3 grounded ideas and judge them through a Carbon proposal × Astra review with a fixed rubric, ending in PURSUE / REFINE / PROBE / ABANDON decided by the human and enforced by `rh gate idea`. Use when asked for research ideas, when judging whether an idea is novel or worth doing, before writing a method, or when an idea seems flashy-but-hollow or mediocre. ABANDON must cite an equivalent published paper.
---

# idea-gate：好 Idea 必须长在证据上，并经得起冷酷审稿

> 防两种失败：**华而不实**（术语漂亮、没有被打破的前提、换个数据集就失效）
> 与**平庸无力**（A+B 缝合、“首次将 X 用于 Y”、增益可被调参解释）。

## 0. 入口条件

- 有 `systematic` 的 OBS 和至少一个 `supported` 的 H（`rh status` 显示前四阶段）；
  只有 OBS 没有 supported H 的 Idea 可以登记，但只能判 PROBE/REFINE，不能 PURSUE。
- 三路文献检索已做（`lit-scout`）；相关论文已做成方法卡（`method-cards`）。

- 先查借鉴池：`rh atlas transfer --abstraction "<去术语化的痛点>" --not-domain <本领域>`（见 `venue-atlas`）。

## 1. Carbon 提出 1–3 个 Idea（不是 10 个）

```bash
rh call agy --tier agy_brain --purpose consult \
  --files research/observations research/hypotheses research/lit/cards.json \
  --prompt "基于 supported 的假设提出 1–3 个 Idea。每个必须写：痛点(OBS)、被打破的前提、核心机制(≤3句)、去术语化抽象、为什么直接套用现有方法必然失效、可迁移洞察、最近工作(CARD)、最可能失败的3个原因及最便宜的证伪实验"
```

逐个登记（字段与门禁一一对应）：

```bash
rh idea new --title "尺度感知的高分辨率旁路：让小病灶绕开瓶颈下采样" \
  --pain OBS-002 --grounded-by H003 \
  --assumption "编码器下采样后小结构仍可分辨" \
  --mechanism "仅对候选小目标区域保留高分辨率特征通路，并在解码端按尺度融合" \
  --abstraction "多分辨率表示中，支撑集远小于采样间隔的信号在抽取时发生混叠丢失" \
  --why-naive-fails "全局提高分辨率显存不可行；通用多尺度融合仍从已下采样的特征出发，信息已经丢失" \
  --insight "任何依赖逐级下采样的稠密预测任务中，小支撑集目标都需要绕开抽取的信息通道" \
  --nearest CARD:xxx,CARD:yyy --lit L001,L002,L003
```

## 2. 针对 Idea 的补充检索（撞车检查）

每个 Idea 至少再做一次 same-track 与 cross-domain 检索（带 `--idea I001`），然后：

```bash
rh lit check --idea I001          # 三路线都要有；FAIL 时不允许 PURSUE
```

API 检索覆盖不到全文细节时，再让网页版 GPT 做一次等价工作排查（见 `web-research`）：

```bash
rh web build --mode novelty --topic "尺度感知的高分辨率旁路" --idea I001
```

发现高度相似的工作 → 进入 `collision-rescue`，不要直接放弃。

## 3. Astra 按固定量表审稿（只读）

```bash
rh call codex --tier codex_critic --purpose review \
  --files research/ideas/I001-*.md research/observations research/hypotheses research/lit \
  --prompt-file "$SKILL_DIR/references/review_rubric.md"
```

`$SKILL_DIR` 指本 SKILL.md 所在目录。量表见 `references/review_rubric.md`；
医学 AI 课题再加 `references/medical_novelty.md` 的检查项。
审稿意见按 fatal/major/minor 分级、每条带依据；它会给出建议判定：

| 判定 | 含义 | 必须满足 |
|---|---|---|
| **PURSUE** | 进入方法设计 | supported 的 H；无 fatal；文献覆盖通过 |
| **REFINE** | 方向对，表述/机制需改 | 列出具体修改项，改完重审 |
| **PROBE** | 关键前提未验证 | 指明要验证的假设 → 回 `probe-loop` |
| **ABANDON** | 放弃 | **必须给出已核验的完全等价已发表工作**（标题、年份、出处）；“方向相近”不算 |

## 4. 分歧处理

- Carbon 与 Astra 对**事实**有分歧（“这个前提在数据上成立吗”）→ `rh referee`，交给实验。
- 对**价值判断**有分歧（“这个贡献够不够顶会”）→ 交给人类，附双方理由。
- ABANDON 的等价工作先核验：`rh lit verify --title "…"`，`unverified` 的不算数。

## 5. 人类拍板并写入判定

```bash
rh decide new --title "I001 是否进入方法设计" --question "Astra 建议 REFINE：…；Carbon 认为 …" \
  --option PURSUE --option REFINE --option PROBE --option ABANDON --recommend REFINE --related I001
rh decide resolve D004 --option PURSUE --note "…"       # 人类在终端执行
rh idea set I001 --verdict PURSUE --status pursuing --add reviews=<handoff-id> --log "D004：人类决定 PURSUE"
rh gate idea I001
```

ABANDON 时：`rh idea set I001 --verdict ABANDON --status abandoned --field equivalent_work="<标题, 会议 年>"`。
被放弃的 Idea 保留在记录里——它们说明了你排除过什么。

## 让 Idea 更“令人兴奋”的三个检验

1. **一句话测试**：能否一句话说清“大家都以为 A，其实在 B 情况下不成立，所以 C”？
2. **迁移测试**：洞察能否迁到另一个任务/模态？只能用在一个数据集上的技巧，难有影响力。
3. **反常识测试**：结果是否会让同行惊讶？完全意料之中的提升，审稿人会觉得是增量。
4. **减法测试**：删掉任何一个模块，故事还成立吗？成立说明那个模块是装饰。
5. **证据测试**：预期在 ≥3 个数据集或设置上一致吗？增益会不会小于种子方差？

给人类汇报前，用 `research-copilot` Skill 附带的研究品味清单（“提交前 10 问”）逐条自查，答不上的如实写出。

## 完成标准

- [ ] 每个 Idea 都有 Astra 审稿 handoff 和人类决策 D
- [ ] 至少一个 Idea 判 PURSUE，且 `rh gate idea I00x` 通过
- [ ] 判 ABANDON 的都写了 `equivalent_work`，且该工作经 `rh lit verify` 核验
