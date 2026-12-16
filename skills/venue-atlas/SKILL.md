---
name: venue-atlas
description: Query and grow the shared top-venue honored-paper atlas (CVPR, ICCV, ECCV, NeurIPS, ICLR, ICML, AAAI, IJCAI, ACM MM, MICCAI; awards, orals, spotlights and highlights of the last five years) to borrow proven mechanisms across fields (`rh atlas search|transfer|gaps|show|note|card|digest`). Use before or during ideation, when asked "别的领域有没有类似的 / 顶会都怎么做", to find borrowing candidates for a diagnosed failure, or when the human asks to build or fill the atlas (follow docs/ATLAS_PLAYBOOK.md). Stores metadata, abstracts and de-jargonised digests only, never PDFs, and complements rather than replaces broad search.
---

# venue-atlas：顶会荣誉论文资产库（跨领域借鉴池）

> 一台机器一个库（默认 `~/.research-atlas/atlas.db`，`RH_ATLAS_HOME` 可改），所有课题共用，越用越好用。
> 只存标题、作者、会议年份、荣誉档位、摘要、去术语化摘要卡和人类笔记；**不下载 PDF，不把整库塞进上下文**：
> 永远先检索出十几条，再按需展开一篇。

## 0. 库是否就绪

```bash
rh atlas status
```

- 显示 10 个会议 × 5 年的覆盖矩阵：A=Award、O=Oral、S=Spotlight、H=Highlight，⚠ 表示缺荣誉档位。
- 库不存在或大片空白：告诉人类“需要先建库，交给 Codex 按 `docs/ATLAS_PLAYBOOK.md` 执行，约需半天到一天，大部分时间在等网络”。
  建库属于批量工程活：用 `rh task new --owner codex_coder` 建任务，人类批准后派给 Sol；摘要卡批量生成可派给 Hydrogen 或走 GPT 网页。

## 1. 借鉴：从我们的失败出发，而不是从关键词出发

先把痛点**去术语化**（英文效果最好）：不说“小病灶分割”，说“tiny structures vanish after strided downsampling”。

```bash
rh atlas transfer --abstraction "tiny structures vanish after strided downsampling" --not-domain medical --tier spotlight+
rh atlas search "uncertainty-aware label noise" --years 2023-2025 --tier oral,award
rh atlas gaps --domain medical --min-tier spotlight
```

- `transfer`：默认只看荣誉论文、排除本领域，按相关度和荣誉档位排序。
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

- 笔记和评分（1–5）会影响以后的检索排序，并且跨课题共享：这就是人类的知识结晶。
- 去术语化摘要卡（问题 / 机制 / 可迁移点 / 前提假设）让跨领域检索更准。缺卡的荣誉论文可以批量补：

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

- [ ] 借鉴候选都来自去术语化的检索，并对应到具体的 OBS/H
- [ ] 每个推荐都回答了“同构问题 / 前提是否成立 / 要改什么”三问
- [ ] 人类的判断已用 `rh atlas note` 留下
