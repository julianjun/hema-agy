---
name: method-cards
description: Build and query a cross-project library of method cards (`rh cards`, stored in ~/.research-cards) that distil each paper into pain point, challenged assumption, de-jargonized mechanism, failure conditions, transferable module and code reproducibility score. Use after screening literature, when looking for a mechanism to borrow, when comparing an idea with nearest work, or when starting a new project that may reuse old reading.
---

# method-cards：把读过的论文变成可迁移的“机制库”

> 论文摘要回答“它做了什么”；方法卡片回答“它为什么有效、在哪会失效、哪一块能搬走”。
> 只有后者能在三个月后的另一个课题里帮到你。

## 检索边界与补读

完整档与部分档中的单点算法机制进入 BM25；领域数据部分档通过 `rh lit takeaways --focus domain_data` 查阅。待选择、浅层与丢弃项不建算法卡。以 evidence_loc 标记实读章节和代码位置。在 scratch/lit-inspect/ 检查官方配置、权重和许可后，用 `rh lit deepen <key> --from-file notes.json --read-depth full-text+code` 同步卡片与总账。JSON 包括 evidence_loc、code_inspection 及有证据的 method_summary、key_findings 等字段。

## 卡片字段（`rh cards add` 生成模板）

| 字段 | 写什么 | 反例 |
|---|---|---|
| 痛点 `--pain` | 它解决的**具体失败现象** | “性能不好”“缺乏鲁棒性” |
| 被挑战的隐含假设 `--assumption` | 前人默认成立、它指出不成立的假设 | 重复方法名 |
| 核心机制的数学抽象 `--mechanism` | 去掉术语后的数学/结构：目标函数、先验、约束、统计量 | “提出了一个新模块” |
| 适用边界与失效条件 `--boundary` | 什么数据/设定下会失效（作者承认的 + 你的推断，分开写） | 空 |
| 可迁移模块 `--transferable` | 哪个部件能搬到别的问题、需要什么前提 | “整个方法都可以用” |
| 源码可复现性 `--repro` + `--repro-score 0-5` | 是否开源、能否跑通、默认配置是否与论文一致 | 未看代码就打分 |
| 与课题的关系 `--relation` | 可选：对应哪个 OBS/H/I | — |

此外：`--abstraction-tags`（如“低秩”“最优传输”“统计先验”“长尾重加权”）是跨课题检索的关键，务必填。

跨领域检索先按 `venue-atlas/references/borrow.md` 查看小批摘要和已保留档案。网页补充、自动操作句和试点提炼仅供筛选，不能直接制成正式方法卡。选中后把原文操作、依赖前提、可迁移推断、失效条件和证据位置分开，保留负结果。

## 建卡

```bash
rh cards add --from L003:4 --link --abstraction-tags "抗混叠,多尺度"      # 从检索结果建卡（自动查重、标记已核验）
rh cards add --title "…" --doi 10.xxxx/… --verify --link                 # 手动建卡前核验存在性
rh cards fill <slug> --pain "…" --assumption "…" --mechanism "…" --boundary "…" \
  --transferable "…" --repro "4 分：官方代码可跑，默认 lr 与论文不一致" --repro-score 4
```

- 建卡会自动查重（DOI / arXiv / 标题相似度 ≥0.92）；已存在则返回旧卡，补充即可。
- 只有读过原文（至少方法与实验部分）才能把卡片从 `draft` 填到 `complete`。
  来自深度调研报告的字段会带“【DR 报告推断，待读原文确认】”前缀——读完原文后改写并删掉前缀。

## 用卡

```bash
rh cards search "下采样 小目标 信息丢失"          # BM25，中英文都可
rh cards search "low-rank prior" --tag 低秩
rh cards show <slug>
rh cards link <slug> --why "启发了 H004 的机制"   # 关联到当前课题（research/lit/cards.json）
```

在 Idea 记录中引用卡片：`rh idea set I002 --add nearest_work=CARD:<slug>`（门禁会检查卡片存在）。

## 维护

```bash
rh cards lint          # 未填完 / 未核验的卡片
rh cards verify --all  # 批量核验存在性
rh cards dedupe        # 可能重复的卡片对
```

## 分工

- Hydrogen（agy_worker）适合批量把入选论文建成草稿卡并整理字段；
- Carbon（agy_brain）负责“数学抽象”和“可迁移模块”两栏（这两栏决定卡片的价值）；
- 人类抽查 `complete` 卡片：抽象是否真的去掉了术语、失效条件是否诚实。

## 完成标准

- [ ] 每篇 `pick` 入选且与 Idea 相关的论文都有卡片，并 `link` 到课题
- [ ] 卡片的“数学抽象”不含领域专有名词；“失效条件”不为空
- [ ] `rh cards lint` 中本课题相关的卡片均已核验
