# 顶会荣誉论文资产库：建库手册（给 Codex 照着执行）

> 人类只需要对 Codex 说：“按 `docs/ATLAS_PLAYBOOK.md` 建资产库，每做完一步汇报 `rh atlas status`。”
> 本手册写给执行方（Sol / `codex_coder`）：每一步都有命令、预期结果和失败时怎么办。
> 资产库只存元数据、摘要、去术语化摘要卡和人类笔记，**不下载 PDF**。

## 目标与验收

- 范围：CVPR、ICCV、ECCV、NeurIPS、ICLR、ICML、AAAI、IJCAI、ACM MM、MICCAI，最近 5 个完整自然年。看板还显示当年，CLI 用 `--years` 指定额外的已发布届次。ICCV 在奇数年、ECCV 在偶数年举办。
- 每个“会议 × 年份”格子：
  1. 有**底表**：该届全部接收论文（含 poster），来自官方或公认的整理来源；
  2. 有**荣誉档位**：该会议实际存在的档位都已标注。各会议的档位不同：

| 会议 | 应该有的荣誉档位 |
|---|---|
| CVPR / ICCV / ECCV | Award（最佳论文及提名、最佳学生论文）、Oral；CVPR 2023 起还有 Highlight |
| NeurIPS / ICLR / ICML | Award（Outstanding Paper 等）、Oral、Spotlight |
| AAAI | Award（Outstanding / Distinguished Paper）；有口头报告名单的年份标 Oral |
| IJCAI | Award（Distinguished Paper）；IJCAI 不公开区分 Oral，覆盖矩阵里的“缺 Oral”可忽略 |
| ACM MM | Award（Best Paper 及提名）、Oral |
| MICCAI | Award（Best Paper、Young Scientist 等）、Oral |

- 用 `rh atlas status` 查漏。每个非空格仍需按官方届次清单逐标题核对，区分未举办、该届没有该荣誉、名单未公开、已核对和待补。以官方信息修正上表的常见档位。
- 每篇按最高荣誉计一次。不能用多档简单相加代替与去重后的官方集合比对。记录来源链接、日期、应有与已有数量、缺失和多出的标题。官方完整名单不可得时标“待核”。
- 每一步的结果追加到任务日志：`rh task log T00x "…"`（先建任务，见第 0 步）。

## 0. 准备

```bash
rh task new --title "建顶会荣誉论文资产库" --owner codex_coder --write-scope "scratch/atlas/" --accept "rh atlas status 每格非空；荣誉档位按手册补齐"
```

```bash
rh atlas plan
```

- 资产库位置：`$RH_ATLAS_HOME/atlas.db`，默认 `~/.research-atlas/atlas.db`，所有课题共用。不要放进课题仓库。
- 预计规模：约 10–15 万篇，数据库几百 MB。下载的原始文件放 `scratch/atlas/`，导入后可以删除。
- 需要能访问的网站：`huggingface.co` 或 `github.com`（paperlists）、`api2.openreview.net`、`papers.miccai.org`、`dblp.org`、`api.openalex.org`。
  有网站访问不了：记录下来并告诉人类，**不要**换用来路不明的镜像。

## 1. 底表：导入 paperlists（覆盖大部分会议）

paperlists 是 Paper Copilot 整理的各会议接收论文列表（JSON，每篇含 title、status、track、作者、摘要等字段）。
二选一下载到 `scratch/atlas/paperlists/`：

```bash
git clone --depth 1 https://github.com/papercopilot/paperlists scratch/atlas/paperlists
```

```bash
huggingface-cli download papercopilot/paperlists --repo-type dataset --local-dir scratch/atlas/paperlists
```

目录结构应为 `cvpr/cvpr2024.json`、`nips/nips2024.json`、`iclr/iclr2024.json` 这样。导入：

```bash
rh atlas import-paperlists scratch/atlas/paperlists --years 2021-2025
rh atlas status
```

- 被拒、撤稿、投稿中的条目会自动跳过；非主会 track（如 Datasets & Benchmarks）保留并标注。
- 已知缺口：MICCAI 不在 paperlists 里；部分会议、部分年份只有 Poster/Highlight，没有 Oral/Award 标记（例如 CVPR 2024）。
  这些由第 2–4 步补。

## 2. OpenReview：ICLR / NeurIPS / ICML 的 Oral 与 Spotlight

OpenReview 越来越多地拒绝匿名访问。让人类提供自己的账号，**只通过环境变量传入，不写进任何文件**：

```bash
export OPENREVIEW_USERNAME='<人类的账号>' OPENREVIEW_PASSWORD='<密码>'
rh atlas harvest openreview --venue ICLR --year 2024
```

对 ICLR、NeurIPS、ICML 的 2021–2025 逐年执行。输出里 `status` 为 401/403 时会给出提示：没有账号就跳过这一步，
用 paperlists 的结果加第 4 步的荣誉任务包。venue id 不对时用 `--venueid` 指定（在 openreview.net 的会议页 URL 里能看到）。

## 3. MICCAI 与其它缺底表的格子

MICCAI 官方开放获取索引（`papers.miccai.org/miccai-<年份>/`）有该届全部论文：

```bash
rh atlas harvest miccai --year 2024
```

逐年执行。某年返回 404 或 0 行：该年索引不在这个网址，改用 DBLP 底表：

```bash
rh atlas harvest dblp --venue MICCAI --year 2022
```

DBLP 的目录键（TOC）是尽力猜测的，多卷会议尤其可能不对：到 `https://dblp.org/db/conf/<会议>/` 找到真实键，
再用 `--toc conf/miccai/miccai2022-1 --toc conf/miccai/miccai2022-2 …` 指定。ACM MM 等 paperlists 缺失的年份同理。

## 4. 荣誉档位补全（最关键的一步）

对 `rh atlas status` 里每个带 ⚠ 的格子，按优先级补：

**4a. 官方页面（首选）**：会议官网的获奖页、口头报告日程。整理成 CSV（表头固定）后导入：

```text
venue,year,tier,title,url
CVPR,2024,award,<论文标题>,<官方页面链接>
CVPR,2024,oral,<论文标题>,<官方页面链接>
```

```bash
rh atlas import scratch/atlas/cvpr2024_honors.csv --source official
```

**4b. 网页版 GPT（官方页面难抓取时）**：生成荣誉任务包，请人类送去 ChatGPT（深度研究模式）并带回：

```bash
rh web build --mode honors --topic "CVPR 2024 荣誉论文" --venue CVPR --years 2024
```

人类带回回复后：

```bash
rh web save-reply WR-007 --file scratch/atlas/wr007_reply.md
rh web ingest WR-007
```

GPT 给出的条目**只会升级底表里已存在的论文**；底表里找不到的标题、核验不通过的标题写进该任务包的 `SUSPECTS.md`，
不会进入资产库。请对照官方页面核对 `SUSPECTS.md`，确认真实的再用 4a 的 CSV 方式导入（标题拼写以官方为准）。

每补完一个会议，跑一次 `rh atlas status` 并把格子状态写进任务日志。

## 5. 补摘要（检索质量的基础）

```bash
rh atlas enrich --tier oral,award --limit 500
rh atlas enrich --tier spotlight,highlight --limit 1000
```

按标题去 OpenAlex 补摘要，荣誉论文优先。可重复执行，直到输出的新增数接近 0。
设置 `RH_CONTACT_EMAIL` 可以进入 OpenAlex 的礼貌通道（只有人类同意时才设置）；遇到限流就等一会儿再跑。

## 6. 去术语化摘要卡（跨领域借鉴的关键）

每张卡四个字段：问题（去掉领域术语）、机制、可迁移点、前提假设。荣誉论文优先，两种方式：

```bash
rh atlas digest export --n 200 --tier oral,award --out scratch/atlas/digest_batch_01.jsonl
```

把这个批次交给 Hydrogen（`agy_worker`，只读调用）按字段填写：

```bash
rh call agy --tier agy_worker --purpose summarize --inline --files scratch/atlas/digest_batch_01.jsonl --prompt "按每行的 title 与 abstract 填写 problem/mechanism/transferable/assumption 四个字段（英文，每项一句，去掉领域术语；摘要不足以判断就写 unknown）。保留 atlas_id 字段，全部结果放在一个 jsonl 代码块里输出"
```

回复保存在 `.research/handoffs/<本次调用>/response.md`（命令输出里有路径），可以直接导入（会自动提取其中的 jsonl 代码块）：

```bash
rh atlas digest import .research/handoffs/20261211-101500-agy_worker-ab12/response.md --by agy_worker
```

或者让网页版 GPT 做（人类当信使，见 `web-research`）：

```bash
rh atlas digest packet --n 80 --tier oral,award
```

摘要卡来自摘要，是二手信息：检索时用于“找到它”，下结论前仍要读原文。

## 7. 抽查与验收

1. `rh atlas status`：逐格对照“目标与验收”。
2. 随机抽 20 篇荣誉论文：`rh atlas search "<标题里的几个词>"` 找到它，`rh atlas show atlas:<编号>`，对照官方页面核对档位、年份、标题。
3. 试一次跨领域检索，确认结果合理：

```bash
rh atlas transfer --abstraction "tiny structures vanish after strided downsampling" --not-domain medical --tier spotlight+
```

4. 把抽查结果（准确率、发现的问题）写进任务日志，`rh task set T00x --status review`，交人类验收。

## 8. 维护

- 每年新一届会议结束后，重复第 1–6 步中对应会议的部分（导入是幂等的：重复导入只会合并和升级，不会重复）。
- 更新了领域或机制词表（`$RH_ATLAS_HOME/lexicon.json`）后：`rh atlas retag`。
- 备份：资产库使用 SQLite 的 WAL 模式，直接复制文件可能不完整。用 Python 标准库做在线备份：

```bash
python3 -c "import sqlite3,os; s=sqlite3.connect(os.path.expanduser('~/.research-atlas/atlas.db')); d=sqlite3.connect(os.path.expanduser('~/.research-atlas/atlas-backup.db')); s.backup(d)"
```

- 人类的笔记与评分（`rh atlas note`）是资产库里最有价值的部分，备份时务必包含。
