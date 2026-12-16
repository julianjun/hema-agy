---
name: venue-atlas
description: Query and grow the shared top-venue honored-paper atlas (CVPR, ICCV, ECCV, NeurIPS, ICLR, ICML, AAAI, IJCAI, ACM MM, MICCAI; awards, orals, spotlights and highlights of the last five years) to borrow proven mechanisms across fields (`rh atlas borrow|borrow-index|search|transfer|gaps|show|note|card|digest`). Use before or during ideation, when asked "别的领域有没有类似的 / 顶会都怎么做", to find borrowing candidates for a diagnosed failure, or when the human asks to build or fill the atlas (follow docs/ATLAS_PLAYBOOK.md). Stores metadata, abstracts and de-jargonised digests only, never PDFs, and complements rather than replaces broad search.
---

# venue-atlas：顶会荣誉论文资产库（跨领域借鉴池）

> 一台机器一个库（默认 `~/.research-atlas/atlas.db`，`RH_ATLAS_HOME` 可改），所有课题共用，越用越好用。
> 只存标题、作者、会议年份、荣誉档位、摘要、去术语化摘要卡和人类笔记；**不下载 PDF，不把整库塞进上下文**：
> 永远先检索出十几条，再按需展开一篇。

## 入口

人说“找论文借鉴”“设计 Methods”或“原方法又带来问题”，先读 `references/borrow.md` 并执行。由本地 Agent 识别痛点和当前证据，自己拟四问。优先 `rh atlas borrow --brief scratch/borrow/issue.json --json`，按本地覆盖修订缺口，默认交付可以手递给网页版 GPT 的 `crossdomain` 完整提示词。已知缺口可直接加 `--web`。无新增证据就复用上次记录。先给每个痛点一个可借操作和一个放弃条件，不替人拍板。下面是备查入口。

## 0. 库是否就绪

```bash
rh atlas status
```

- CLI 默认 10 个会议近 5 个完整自然年，看板还显示当年。A=Award、O=Oral、S=Spotlight、H=Highlight。⚠ 是核对提醒。逐届查官方接收名单、荣誉类别、来源与遗漏。仅有计数不能证明完整。
- 库不存在或大片空白：告诉人类“需要先建库，交给 Codex 按 `docs/ATLAS_PLAYBOOK.md` 执行，约需半天到一天，大部分时间在等网络”。
  建库属于批量工程活：用 `rh task new --owner codex_coder` 建任务，人类批准后派给 Sol；摘要卡批量生成可派给 Hydrogen 或走 GPT 网页。

## 1. 借鉴：从我们的失败出发，而不是从关键词出发

先把痛点**去术语化**（英文效果最好）：不说“小目标分割”，说“tiny structures vanish after strided downsampling”。

```bash
rh atlas transfer --abstraction "tiny structures vanish after strided downsampling" --not-domain medical --tier spotlight+
rh atlas search "uncertainty-aware label noise" --years 2023-2025 --tier oral,award
rh atlas gaps --domain medical --min-tier spotlight
```

- `transfer` 默认按荣誉档位池查，需明确 `--not-domain` 才会排除指定领域。逐届核定的正式池用 `borrow`。
- `gaps`：别的领域荣誉论文常用、本领域罕见的机制，附近两年的趋势：用来发现“还没人搬过来”的方向。
- 领域名：medical、3d-vision、video、driving-robotics、remote-sensing、generation、low-level-vision、recognition、multimodal、nlp-llm 等（检索结果里每篇都带 `atlas:<编号>`，`show`、`note`、`card` 都用这个编号）。

## 2. 展开、判断、落地

```bash
rh atlas show atlas:123
rh atlas card atlas:123 --why "它的尺度保持机制可能对应 OBS-002 的下采样丢失"
```

- 对每个候选回答三问：它解决的同构问题是什么？它依赖的前提在我们的数据上成立吗？直接搬过来为什么会失败、要改什么？
- 值得深挖的进 `card`（生成方法卡片并关联本课题），需要读全文的交给 `web-research` 的 `deepread` 模式，或请人类精读。
- 向人类汇报时最多推荐 3 个借鉴点，每个配一个最便宜的探针（见 `probe-loop`）。

## 3. 越用越好用：留下人类的判断

```bash
rh atlas note atlas:123 "机制简单，但依赖大 batch；我们显存不够" --rating 4
rh atlas digest add atlas:123 --problem "…" --mechanism "…" --transferable "…" --assumption "…"
```

- 笔记和评分跨课题共享，影响 `search` 和 `transfer`。`borrow` 的前三席按查询相关性保留。
- 去术语化摘要卡有助阅读，不预设能改善排序。只按需提炼高价值候选，批量补卡前先做同池对照。

```bash
rh atlas digest packet --n 80 --tier oral,award
```

它会生成一个 `digest` 模式的网页调研任务包，按 `web-research` 第 2–3 节送出、带回、入库即可写入资产库。

## 4. 纪律

- 资产库是借鉴池，**不能代替**广泛检索：撞车排查、Baseline 选择仍然要用 `web-research` 与 `lit-scout`。
- 档位以官方来源为准：GPT 网页给出的荣誉清单只有在核验通过、会议年份一致时才会写入（`rh web ingest` 自动把关）。
- 摘要卡和 GPT 提炼都是二手信息，写进 Idea 论证前要对照原文。
- 不要为了“覆盖率好看”导入被拒稿或撤稿的论文：导入时会自动跳过。

## 完成标准

- [ ] 借鉴候选都来自去术语化的检索，并对应到具体的 OBS/H 或标为待验证场景
- [ ] 每个推荐都回答了“同构问题 / 前提是否成立 / 要改什么”三问
- [ ] 经人类确认可跨课题共享的判断才用 `rh atlas note` 留下
