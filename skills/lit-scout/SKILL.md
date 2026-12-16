---
name: lit-scout
description: Systematic three-route literature search (same-track, failure-phenomenon, de-jargonized cross-domain) with logged queries, venue/oral flags, screening and citation verification via `rh lit`. Use before proposing or judging any idea, when checking novelty or collisions, when a failure needs prior explanations, or when verifying references. Prevents lazy single-query searching.
---

# lit-scout：三路检索，防偷懒、防幻觉

> 真正能救一个 Idea 的论文，常常不在你的关键词里：HorusEye 的突破来自追问“log-Poisson 噪声假设”，
> 而不是搜“更好的去噪网络”。所以检索必须覆盖三条路线，并且每一次检索都留下日志。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 检索后的保留程度

单篇标题、链接、arXiv、DOI、PDF/Markdown/TXT 使用 `rh lit add <target>`。可显式传 --tier shallow、partial 或 full，部分档用 --focus domain_data 或 algo_idea。

**分级由你来做**，人类只看你真拿不准的少数（研究员没读过论文，只凭出处让人分级是形式审核）：

```bash
rh lit triage list --json
rh lit triage ai --decisions scratch/triage.json --apply
```

`scratch/triage.json` 是列表：`[{"key" 或 "title": "…", "tier": "full|partial|shallow|reject|ask_human", "role": "pain|method|baseline|map", "focus": "partial 时填", "reason": "一句话理由"}]`。不加 `--apply` 只预览。
按用途读：领域资料只取痛点与数据事实（role=pain）；顶会顶刊取 motivation 与方法（role=method）。
`ask_human` 不超过 10%（至少可留 3 篇）。研究员已裁决的条目你不覆盖。课题 venue_policy.json 位于 research/lit，
可配置 whitelist、blacklist 名称列表与 journal_if 名称到 IF 数值的字典（领域期刊由 `rh pack apply` 写入）。网页报告的影响因子估计只供展示。

**文献是地图，不是教条**：检索的目的是知道“别人做过什么、从哪些角度做过”，不是让论文替你出主意。
探索阶段先做盲探（`explore` 技能），再翻地图；论文里没被检验过的前提记进 `research/lit/DOUBTS.md`，当作靶子。

## 三个文献来源，各司其职

| 来源 | 擅长 | Skill |
|---|---|---|
| 网页版 GPT（人类当信使） | 广度与全文阅读：方向版图、Baseline 候选、精读提炼 | `web-research` |
| `rh lit search`（本 Skill） | 可复查的检索日志、撞车排查、引用核验 | `lit-scout` |
| 顶会荣誉论文资产库 | 跨领域借鉴：别的领域已被证明有效的机制 | `venue-atlas` |

网页 GPT 推荐的论文同样要过 `rh lit verify`（`rh web ingest` 已自动做了）。

## 规则

1. **只用 `rh lit search` 检索**（它会写 `research/lit/L00x-*/log.md + results.jsonl`）。凭记忆“列论文”不算检索。
2. 三条路线都要有：`same-track`、`failure`、`cross-domain`。`rh lit check` 不过，不得进入 `idea-gate` 的 PURSUE。
3. 引用任何论文之前先核验：`rh lit verify`。`unverified` 不得引用；`verify_pending` 不是假，但要标注。
4. 每一轮检索都要**筛选**：`rh lit pick` 写下入选理由；只搜不读等于没搜。

## 路线 1：同赛道（same-track）

目的：近 3 年强 Baseline、SOTA、经典方法，以及它们**承认的局限**。

```bash
rh lit search --route same-track -q "small lesion segmentation CT" -q "tiny tumor segmentation 3D" \
  --since 2022 --sources arxiv,openalex,s2,openreview
```

- 换 3 种以上说法（任务名、数据集名、方法族名）；`--since` 覆盖近年，再不带 `--since` 搜一次经典。
- 结果中 `top`/`★oral`/`★spotlight` 标记来自数据源（OpenReview 决定、OpenAlex 收录列表），未知就是未知。
  `not-accepted`（被拒/投稿中）与 `workshop` 不能当作“顶会已发表”。

## 路线 2：失败现象（failure）

目的：谁也遇到过我们诊断出的失败？他们怎么解释？（可以跨任务）

```bash
rh lit search --route failure --obs OBS-002 \
  -q "segmentation fails on small objects downsampling" -q "resolution loss tiny structures encoder stride"
```

- 查询用**现象**描述（“小目标在下采样后消失”），不要用方法名。
- 必须 `--obs` 关联诊断记录（没有 OBS → 先做 `diagnose-failures`）。

## 路线 3：跨域抽象（cross-domain）——最容易被偷懒跳过，也最可能出好 Idea

步骤：
1. 先把问题写成**不含本领域术语**的数学/结构描述（至少 2 种视角），例如：
   - “在强背景噪声中估计稀疏、极小支撑集的位置” → 信号检测、天文点源检测、遥感小目标；
   - “多尺度表示中高频小结构的信息在下采样时被混叠” → 信号处理抗混叠、小波。
2. 每种抽象一次检索：

```bash
rh lit search --route cross-domain --abstraction "强噪声中估计稀疏极小支撑集" \
  -q "sparse support recovery small targets heavy noise" -q "point source detection low SNR"
```

3. 工具会提醒你查询里残留的本领域术语（`project.md` 的 `domain/task/jargon`）——去掉它们再搜。
4. 跨域结果噪声大是正常的：重点看**机制**是否同构，而不是题目是否相关。

需要发散更多抽象视角时，请 Carbon 帮忙（只读）：
`rh handoff agy --about OBS-002 --goal "去术语化并给跨域检索词"`

## 筛选与沉淀

```bash
rh lit show L003 --top 30
rh lit pick L003 4 9 --why "同样在下采样前做抗混叠，正好对应 H003 的机制"
rh lit pick L003 --done                       # 本日志看完了
rh cards add --from L003:4 --link             # 有迁移价值的论文 → 方法卡片（见 method-cards）
rh lit check                                  # 覆盖检查
```

## 核验引用（写 Idea、写论文、吸收外部报告时）

```bash
rh lit verify --title "Single Image Haze Removal Using Dark Channel Prior" --year 2009 --venue CVPR
rh lit verify --input refs.bib              # 也支持 .json / .jsonl
```

| 状态 | 含义 | 处理 |
|---|---|---|
| verified | 权威源找到 | 可引用；若有 `venue_unconfirmed`/`year_mismatch` 警告，按源数据改正 |
| unverified | 所有源都明确找不到（或 arXiv 号对应的是另一篇） | **极可能是幻觉**，删除 |
| verify_pending | 网络/限流/被拒，没能核验 | 稍后重试或人工核对，不当作假 |

数据源受限时：设置 `S2_API_KEY`、`OPENALEX_API_KEY`；`RH_CONTACT_EMAIL` 只在你同意时设置。

## 输出给下游

- `idea-gate` 需要：每个 Idea 的 `--lit L00x`（相关检索日志）与 `--nearest CARD:…`（最接近的工作）。
- `collision-rescue` 需要：撞车论文的卡片与它覆盖的维度。

## 完成标准

- [ ] `rh lit check` PASS（三路线、≥3 个查询、≥2 个有效数据源；跨域 ≥2 种抽象）
- [ ] 所有日志都已筛选（`pick … --done`），入选论文写了理由
- [ ] 将被引用的论文都已 `verify`；没有 `unverified` 进入任何记录
