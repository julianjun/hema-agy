---
name: web-research
description: Let ChatGPT on the web do the heavy reading while the human acts as courier, then verify and ingest what comes back (`rh web build|save-reply|ingest|followup|reading|mark`). Use for broad first reading of a new direction, choosing strong baselines, cross-domain mechanism hunting, deep extraction of specific papers, novelty or collision checks before pursuing an idea, and filling the venue atlas (honors and digest modes). Every returned reference is checked against real metadata before it can become a card, a reading-list entry or an atlas row.
---

# web-research：让网页版 GPT 读论文，人类当信使，我们把关真伪

> 网页版 GPT（尤其“深度研究”模式）能连续读几十篇全文，比我们在终端里逐篇检索快得多，但会编造论文。
> 分工：**Agent 出题 → 人类送题与带回 → Agent 核验入库并直接分级 → 人类只看 AI 真拿不准的少数几篇**。
> 文献是地图，不是教条（docs/DESIGN_SOUL.md ③④⑤）：只提取版图、带条件的主张和未检验的前提，按用途读。

## 何时用哪种模式

| 时机 | 模式 | 产出 |
|---|---|---|
| 刚拿到方向（常常是导师给的综述题目） | `survey` | 有全文依据的路线、实验事实和局限，篇数按证据覆盖决定 |
| 要选复现对象 | `baselines` | 可比的强 Baseline：代码、数据集、指标数字、复现难度 |
| 有痛点、Idea、Methods 需求或上一步有副作用 | `crossdomain` | 按 `venue-atlas/references/borrow.md` 从证据写公开说明，搜顶会主会和顶刊的同构操作，无需获奖 |
| 有几篇必须吃透、人来不及读 | `deepread` | 逐篇：问题、前提假设、机制、可迁移点、局限 |
| 准备 PURSUE 一个 Idea 之前 | `novelty` | 最相近工作与差异，等价工作排查 |
| 补顶会资产库 | `honors` / `digest` | 荣誉论文清单 / 去术语化摘要（见 `venue-atlas`） |

还没有任何实验时优先用 `survey`、`baselines` 和 `deepread`；`crossdomain` 和 `novelty` 需要我们自己的证据才有价值。

## 1. 生成任务包

**防漏检**：写包前先列出你确信好的检索必定会找到的 3–6 篇代表作（经典 baseline、该方向奠基工作），用 `--known`
传入。它们**不会写进任务包**，回传后自动计算召回率；召回低于 70% 说明检索式覆盖不足，先在本地核查缺口。补查时用 `rh web followup` 保留隐藏对照。研究员要求单次检索时不自动追加网页会话，优先自己核对公开来源。
**防过检**：任务包自带纳入标准 R1–R4，每篇必须写满足哪条，说不出的你在分级时按低相关处理。
硬约束中可公开的条目、领域包提供的权威出处会自动写进任务包。

首轮先读 `references/survey.md`。基于具体任务写中性主题和四路 `--track`，可复用该文档的结构，必须改成当前课题的术语与约束。首轮不为假设找支持、不问选题、不要求凑篇数。网页任务包本身不会调用大模型，逐句检查后才给人类。

```bash
rh web build --mode baselines --topic "小目标分割的强基线" --years "2022–2025" --known "Segment Anything"
rh web build --mode crossdomain --brief scratch/borrow/issue.json
rh web build --mode deepread --topic "两篇 Baseline 精读" --paper "Segment Anything" --paper "Masked Autoencoders Are Scalable Vision Learners"
rh web build --mode novelty --topic "尺度感知的跳连门控" --idea I001
```

生成 `research/lit/web/WR-00x-<模式>-<主题>/`：`PACKET.md`（背景、约束、已读论文、任务、输出格式）、
`PROMPT.md`（短提示词）、`FULL_PROMPT.md`（不能上传附件时整段粘贴）、`README.md`（给人的三步走）。
首轮只带你明确写入的公开检索范围和去重用的已排除标题。其余模式显式提供所需公开信息。
**不要放入**原始数据、主体信息、未公开的代码或结果数字（只用文字描述现象）。

## 2. 交给人类（用这段话告诉他，不要让他记命令）

```text
👉 需要你做（WR-002，约 2 分钟操作 + 等它读完）：
1. 打开看板「文献与调研 → 网页任务包」→ 点 WR-002 → “下载 PACKET.md”和“复制短提示词”；
2. ChatGPT 网页版新建对话，选“深度研究”（没有就打开“搜索”），上传 PACKET.md，粘贴提示词发送；
3. 写完后点回复下方“复制”，粘贴回看板的回复框点“保存”，或者直接发给我。
```

## 3. 回复带回后：保存 → 核验入库

跨领域包只读取显式公开问题，无需人先挑论文。跨领域回复走 `rh web ingest`，存在性、来源、年份、主会或期刊身份、操作和可核验位置有缺口的只留包内。通过筛查仅进待选，仍需对照官网原文。回传的自报荣誉不得写入 Atlas。网页未搜到不等于不存在。追问保持同一来源要求。

人类在看板保存过，直接入库；人类把回复发给你，先写进 `scratch/` 再保存（旧回复会自动保留为 `reply.v2.md` 等）：

```bash
rh web save-reply WR-002 --file scratch/wr002_reply.md
rh web ingest WR-002
```

`ingest` 会：
- 解析回复里的论文块（```paper 键值块、```jsonl 或 CSV 表格）；
- 用真实元数据逐条核验：标题、年份、会议对不上的标为 `unverified`，写进 `SUSPECTS.md`，**不得引用**；
- 新 survey 即使主会也先进入待选区。已保留和已排除的决定不被首轮覆盖。其他模式沿用分级准入。首轮 `packet.json` 的 coverage 记录各路数量，核对缺路、协议混用和重复版本。按用途分级后查看 `research/lit/PRACTICES.md`，检查惯例的独立来源、反例与边界。
- **入库后由你直接分级**（研究员没读过这些论文，只凭出处让人分级是形式审核）。逐篇按用途判断：
  `role` = pain（领域资料：只取痛点与数据事实）/ method（顶会顶刊：motivation 与方法）/ baseline / map（版图），
  再定 full / partial / shallow / reject，写一句理由。只有真拿不准的把 tier 设为 `ask_human`（不超过 10%，至少可留 3 篇），
  看板只把这些推给研究员。研究员的决定你永远不覆盖。

```bash
rh lit triage list --json
rh lit triage ai --decisions scratch/triage_wr002.json
rh lit triage ai --decisions scratch/triage_wr002.json --apply
```

- 每篇的 claims 与 untested_premise 会汇成 `research/lit/DOUBTS.md`（可质疑清单），探索时把它们当靶子，不当结论。
- 正式档案按实际阅读深度与章节、表号或仓库定位标注来源。全文/代码缺口用 `rh lit deepen` 补齐，领域与数据结论见 `rh lit takeaways --focus domain_data`。历史调研包用 `rh web retriage WR-001` 重分流。原始回复保留作溯源。
- 网页端负责通读与客观提取。检索说明列领域词、去术语化方法词、锚点论文的前向引用与后向参考。优先高可信主会与研究期刊，例外文献填写独有价值；篇数随证据决定。

返回码 1（BLOCKED）表示可疑引用比例过高：告诉人类，并用追问包让 GPT 自己更正：

```bash
rh web followup WR-002
```

## 4. 向人类汇报分流和证据覆盖

- 首轮概括已测事实、惯例、反例、缺口。未检验不等于不成立。
- 分列直通文献和待选择区文献，标注可复用的事实、查到的原表及缺失的代码证据。
- 首轮只说邻域和通用工作的可比条件。进入机制迁移阶段后再讨论如何改造。
- 可疑与待核验的条目单独列出，并说明不能引用。

阅读进度由人类在看板勾选，或者你代为记录：

```bash
rh web mark "U-Net" --state reproducing --note "选作主 Baseline"
rh web reading
```

## 5. 纪律

- 用实读证据定位复用档案。遇到版本冲突、关键数字或复现配置缺口时追溯相应原表、章节或代码。
- 核验不通过的论文不得出现在卡片、Idea 或论文草稿中。
- 一个任务包只问一类问题；问题越具体，回复质量越高。追问用新的任务包，不要在同一对话里无限追问。
- 复现 Baseline 前由执行者核对原文评测设置、官方配置与权重版本，用 `rh lit deepen` 写回实查结果。
- 回复里的数字（指标、参数量）只作参考，复现以官方代码和我们自己的实验为准。

## 完成标准

- [ ] 任务包已生成，人类知道怎么送、怎么带回
- [ ] `rh web ingest` 已运行，`READING_LIST.md` 已更新，`SUSPECTS.md` 中的条目没有被引用
- [ ] 已向人类汇报直通、待选和补读状态，并给出对应入口
