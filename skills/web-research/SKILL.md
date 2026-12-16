---
name: web-research
description: Let ChatGPT on the web do the heavy reading while the human acts as courier, then verify and ingest what comes back (`rh web build|save-reply|ingest|followup|reading|mark`). Use for broad first reading of a new direction, choosing strong baselines, cross-domain mechanism hunting, deep extraction of specific papers, novelty or collision checks before pursuing an idea, and filling the venue atlas (honors and digest modes). Every returned reference is checked against real metadata before it can become a card, a reading-list entry or an atlas row.
---

# web-research：让网页版 GPT 读论文，人类当信使，我们把关真伪

> 网页版 GPT（尤其“深度研究”模式）能连续读几十篇全文，比我们在终端里逐篇检索快得多，但会编造论文。
> 分工：**Agent 出题 → 人类送题与带回 → Agent 核验入库 → 人类读核验过的必读清单**。

## 何时用哪种模式

| 时机 | 模式 | 产出 |
|---|---|---|
| 刚拿到方向（常常是导师给的综述题目） | `survey` | 20–35 篇的版图、主流路线、开放问题、必读清单 |
| 要选复现对象 | `baselines` | 8–15 个强 Baseline：代码、数据集、指标数字、复现难度 |
| 诊断出系统性失败之后 | `crossdomain` | 别的领域解决同构问题的机制（包里会自动带上我们的 OBS/H） |
| 有几篇必须吃透、人来不及读 | `deepread` | 逐篇：问题、前提假设、机制、可迁移点、局限 |
| 准备 PURSUE 一个 Idea 之前 | `novelty` | 最相近工作与差异，等价工作排查 |
| 补顶会资产库 | `honors` / `digest` | 荣誉论文清单 / 去术语化摘要（见 `venue-atlas`） |

还没有任何实验时只用 `survey` 和 `baselines`；`crossdomain` 和 `novelty` 需要我们自己的证据才有价值。

## 1. 生成任务包

```bash
rh web build --mode survey --topic "医学图像小病灶分割" --extra "导师希望投 MICCAI 或 CVPR；只要有代码的工作优先"
rh web build --mode baselines --topic "CT 小病灶分割" --years "2022–2025"
rh web build --mode crossdomain --topic "下采样导致的小结构信息丢失"
rh web build --mode deepread --topic "两篇 Baseline 精读" --paper "nnU-Net" --paper "2312.00001"
rh web build --mode novelty --topic "尺度感知的跳连门控" --idea I001
```

生成 `research/lit/web/WR-00x-<模式>-<主题>/`：`PACKET.md`（背景、约束、已读论文、任务、输出格式）、
`PROMPT.md`（短提示词）、`FULL_PROMPT.md`（不能上传附件时整段粘贴）、`README.md`（给人的三步走）。
包里自动带上课题方向、算力与导师约束、已有的现象和假设、已读论文（避免重复推荐）。
**不要放入**原始数据、病人信息、未公开的代码或结果数字（只用文字描述现象）。

## 2. 交给人类（用这段话告诉他，不要让他记命令）

```text
👉 需要你做（WR-002，约 2 分钟操作 + 等它读完）：
1. 打开看板「网页调研」→ 点 WR-002 → “下载 PACKET.md”和“复制短提示词”；
2. ChatGPT 网页版新建对话，选“深度研究”（没有就打开“搜索”），上传 PACKET.md，粘贴提示词发送；
3. 写完后点回复下方“复制”，粘贴回看板的回复框点“保存”，或者直接发给我。
```

## 3. 回复带回后：保存 → 核验入库

人类在看板保存过，直接入库；人类把回复发给你，先写进 `scratch/` 再保存（旧回复会自动保留为 `reply.v2.md` 等）：

```bash
rh web save-reply WR-002 --file scratch/wr002_reply.md
rh web ingest WR-002
```

`ingest` 会：
- 解析回复里的论文块（```paper 键值块、```jsonl 或 CSV 表格）；
- 用真实元数据逐条核验：标题、年份、会议对不上的标为 `unverified`，写进 `SUSPECTS.md`，**不得引用**；
- 对核验通过、标为必读或高相关的论文生成方法卡片（出处标注“GPT-web 提炼，待精读确认”）；
- 更新 `research/lit/READING_LIST.md`：🎯 Baseline 候选 / 📌 必读 / 🌉 跨域灵感 / 👀 略读 / ❌ 查无此文。

返回码 1（BLOCKED）表示可疑引用比例过高：告诉人类，并用追问包让 GPT 自己更正：

```bash
rh web followup WR-002
```

## 4. 向人类汇报（重点讲“为什么读”，不是列清单）

- 每个方向：主流路线 2–4 条，各自的核心假设与短板；
- **推荐亲自精读的 2–3 篇**（通常是 Baseline 候选）：为什么是它、读哪几节、读完要回答什么问题；
- 跨域灵感：它解决的同构问题是什么，借过来要改什么；
- 可疑与待核验的条目单独列出，并说明不能引用。

阅读进度由人类在看板勾选，或者你代为记录：

```bash
rh web mark "nnU-Net" --state reproducing --note "选作主 Baseline"
rh web reading
```

## 5. 纪律

- GPT 网页版的结论都是**待核验的线索**，不是事实：进入论文正文和 Idea 论证前，关键机制要对照原文核实（`deepread` 或人类精读）。
- 核验不通过的论文不得出现在卡片、Idea 或论文草稿中。
- 一个任务包只问一类问题；问题越具体，回复质量越高。追问用新的任务包，不要在同一对话里无限追问。
- 人类必须亲自读 Baseline 论文：GPT 的摘要不能代替复现前的精读。
- 回复里的数字（指标、参数量）只作参考，复现以官方代码和我们自己的实验为准。

## 完成标准

- [ ] 任务包已生成，人类知道怎么送、怎么带回
- [ ] `rh web ingest` 已运行，`READING_LIST.md` 已更新，`SUSPECTS.md` 中的条目没有被引用
- [ ] 已向人类讲清 2–3 篇必须亲自精读的论文及理由
