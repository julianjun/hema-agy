# Research Harness 0.3.0

[开始使用](docs/USER_GUIDE.md) · [云端与本地开发](AGENTS.md) · [设计灵魂（改代码前必读）](docs/DESIGN_SOUL.md) · [研究问题与证据示例](skills/research-copilot/references/research_taste.md) · [安装验收](docs/ACCEPTANCE_CHECKLIST.md)

**[打开课题看板和交接索引](packs/hematology-cell-fm/project/snapshot/README.md)** · [云端计划、复核和同步说明](packs/hematology-cell-fm/project/README.md)

克隆后运行 `./bin/cloud` 看主线索引，`./bin/cloud dash` 打开研究看板，`./bin/cloud check` 离线核对汇总计数、实验表和文献库。无需模型或 GPU。课题数据以当前快照为准。

在课题目录对 Codex 或 Agy 说 **“开工。现在最值得追问什么？给我证据和选项，等我选。”** 网页端查原始事实，本地助手提出可区分的问题。你决定方向和资源。实验结果可以引出新分支，旧判断和反例仍可回查。

**日常不用背命令。** 打开看板的「指南」可以直接复制话术。默认自己转发两端的委托。只问建议不会启动实验或调用另一个助手。

适用于 Linux 上的 AI 研究课题。核心与看板使用 Python ≥ 3.9 标准库，15 个技能支持 Codex、Antigravity 和 Claude Code。只使用一个助手也能维护记录。

## 接力协作：执笔方出点子，Codex 落地，你拍板

每轮的方案和小结由你挑的执笔方来写：Gemini 网页版、Claude 云端或本机 Agy。服务器上的 Codex 负责打包你的原话、查证审稿、执行实验和核对事实。你是唯一的传话人，看板上每一步都有“复制给 …”按钮，复制到的就是要发的原话。

- Codex 审稿先说值得做的地方。分歧最多 3 条，理想条件做不到不算分歧。有分歧退回执笔方一次，它可以反驳，剩下的并排交你拍板。
- Codex 不把执笔方的话改成术语。小结里读错的数字按原口吻就地改正，原文留档。
- 研究记录（除数据外）自动推到公开 GitHub 仓库，Gemini 网页版导入仓库就能读到全部背景。

一页说明见 [docs/RELAY.md](docs/RELAY.md)。

## 0.3：研究漏斗

```
硬约束 ─▶ 资料（版图，不是教条）─▶ 探索（大量小实验）─▶ 发现（你来标红/删除）─▶ 痛点（四条标准）─▶ 方法（借一个、测一下、补漏洞）
```

- **硬约束**（`rh constraint`）：导师指定的课题、算力、数据限制等，写下来后每一步都必须遵守，只有你能撤销。
- **资料**：AI 写检索提示词（埋入已知论文检验召回）、核验、按用途分级入库，只把真拿不准的几篇推给你；论文里没被检验的前提汇成“可质疑清单”。
- **探索**（`explore` 技能）：不预设假设，跑前写预期；按经验库（`rh playbook`）里十多个“体检角度”铺开小实验，并检索领域外的分析工具。
- **发现**（`rh finding`）：只写“预期 vs 实际、有多大、复现没有”，不附下一步。你在看板上 ⭐ 标红、🗑 删除、📝 批注、↑ 升为痛点。
- **痛点**（`rh pain`、`pain-gate` 技能）：实验验证、真实场景有害、简单修复不够、领域内没解决好，四条齐了由你判断。
- **方法**（`method-design`）：先抽象到数学层，只从顶会顶刊借（白名单见 `config/venues.json`），一块一块长出来。

领域内容（具体疾病、数据集、模型名）放在 `packs/<领域>/`，通用部分可直接做成插件。经验库分三层：随插件发布的种子库、本机通用库、本课题库。

## 它解决什么问题

| 你担心的事 | 本项目的做法 |
|---|---|
| 项目乱成一团，文件到处堆 | `rh init` 接管目录：只扫描、生成整理计划，人类确认后才移动；权重/数据永不移动、永不删除，可一键撤销 |
| 实验做过就忘，结论找不到 | 实验账本 `rh exp`：`--purpose` 必填，跑完必须 `close` 写结论，否则形成“复盘债”并在看板置顶 |
| 研究链路断了，忘了提过什么假设 | 疑问、惯例或现象 → 追问 Q → 假设 H → 实验 EXP → 后续追问或想法 I，全部编号互链；`rh trail I001` 一键打印证据链 |
| AI 的 Idea 华而不实 / 平庸 | 推进 Idea 需要有真实观察或实验、得到探针支持的假设和人类决定。`rh gate idea` 检查缝合与套壳 |
| Baseline 被压低、配置漂移造成假痛点 | `baseline-audit`：论文声明 / 官方默认 / 实际生效三列对齐表，未通过 `rh gate baseline` 不得用于诊断和对比 |
| AI 搜文献偷懒、漏掉跨领域论文 | 三路检索（同赛道 / 失败现象 / 去术语化跨域抽象）全部留日志；覆盖不够，Idea 不能判 PURSUE |
| AI 编造论文、编造结果 | `rh lit verify` 多源核验；看板与记录只显示实际运行产生的数据 |
| 两个 AI 吵个没完 | 事实性分歧最多 2 轮，之后 `rh referee` 生成最小可证伪实验，让实验裁判 |
| 想让网页版 ChatGPT 读大量论文 | `rh web`：生成任务包 → 人类当信使送去并带回 → 书目核验 → AI 按用途分级、研究员核对疑问 → 惯例、反例和精读清单 |
| 想借鉴别的领域的顶会工作，又不想把 PDF 全塞进上下文 | `rh atlas`：10 个顶会近 5 年荣誉论文资产库（只存元数据与摘要），去术语化跨域检索，人类笔记越用越准 |
| 想法和收获散落在聊天记录里，回头找不到 | 看板笔记（按 `n` 随手记，追加写入、立即落盘）、方向演化记录、时间线与实验故事卡；Agent 开工先读笔记 |
| 新手不知道的隐含要求（数据泄漏、种子、评测口径） | Codex 动手前列出隐含要求与默认做法，有歧义就停下来给选项；审稿档专门检查 |
| AI 擅自改代码、越界 | Read-Only First：排查/审稿类调用强制只读。桥接写入须有任务批准和写入范围，快照提示可能的范围外变化 |

## 工作流与分工

```
          人类：说大白话、读关键论文、在看板上拍板（Baseline / PURSUE / Pivot / 大算力）与批准任务
                 │
 research-copilot（听懂人话、选 Skill、四块式汇报）
                 │
 web-research ─▶ baseline-scout ─▶ baseline-audit ─▶ diagnose-failures ─▶ probe-loop ─▶ idea-gate ─▶ method-design
 (GPT 网页广读)    (SCOUT.md)       (对齐表+复现)      (切片→OBS→Q→H)        (探针→H 支持)  (Carbon×Astra)  (递进模块+消融)
                 │                                                                              │
 横向贯穿：exp-ledger（实验账本） · lit-scout（API 检索与核验） · venue-atlas（顶会借鉴池） · method-cards（方法卡） · collision-rescue（撞车救援）
```

| 角色 | CLI · 档位（默认 effort） | 负责 | 不做 |
|---|---|---|---|
| **Carbon** | agy · `agy_brain` (`medium`) | 科研大脑、全局计划、诊断深挖、跨领域抽象、方法设计、写无歧义任务 Spec | 不直接大改代码 |
| **Neon** | agy · `agy_coder` (`high`) | Agy 日常主力干活档：常规分析，或按 Codex/Carbon 批准的 Spec 落地代码 | 无批准任务不写业务代码 |
| **Hydrogen** | agy · `agy_worker` (`xhigh`) | 简单重复、大批量耗额度工兵（方法卡片草稿、长日志摘要、归档） | 不做研究方向判断 |
| **Astra** | codex · `codex_critic` (最新 · `xhigh`) | 冷酷只读审稿、配置对齐审计、根因分析、Claim 审计；或只读起草严谨计划 | **永远不改文件** |
| **Sol** | codex · `codex_coder` (最新 · `xhigh`) | 核心代码与实验执行主力（按 Spec 落地）；也可起草工程任务派给 `agy_coder` | 不擅自改超参 / 预处理 / 评测协议 |
| **你** | 看板 / 独立终端 | 在看板「总览」点“批准 / 拍板”（或终端 `rh task approve`、`rh decide resolve`）；`rh init --apply-plan` | — |

> 审批与拍板只能由人类完成：看板写入需要每次启动随机生成的令牌，Agent 被规则禁止调用；终端命令在 AI 的伪终端（PTY）或非交互环境中会被自动识别并拦截。

## 在云端开发框架

打开 `main` 后先看 [AGENTS.md](AGENTS.md)。在 Linux 仓库根目录执行以下命令即可体验从主线到首轮派活的流程。示例使用临时目录，不需要真实研究资料、API 密钥或模型账户。

```bash
python3 tools/dev.py smoke
python3 tools/dev.py demo --port 8765  # 只读预览，Ctrl-C 退出
python3 tools/dev.py check             # 自检和全套单元测试
```

预览只监听本机。远程开发时可用开发环境的私有端口转发。GitHub Actions 在推送到 `main` 和面向 `main` 的拉取请求上执行同一套检查。

### 把云端改动接回已安装的课题

云端改动合入 `main` 后，在本地原来的框架源码目录运行。先确认当前分支为 `main` 且工作区干净，把 `project` 换成已有课题的绝对路径。

```bash
git status -sb
project="$HOME/my-project"
git pull --ff-only origin main &&
  python3 tools/dev.py check &&
  bash tools/install.sh --scope project --target all --project "$project" &&
  ./bin/rh --project "$project" init &&
  ./bin/rh --project "$project" doctor
```

CLI 和软链会直接读取新源码。安装器会核对并刷新项目级的 Codex 技能副本，`init` 会更新受管规则区块。遇到分支分叉或自定义技能冲突时保留本地改动，核对差异后再继续。重新打开助手会话，重启正在运行的看板。课题记录、共享资产库、数据和本机凭据都留在原环境。

## 安装（Linux 服务器）

请从已有的本地 0.3.0 源码或解压后的发行包安装。把源码留在稳定路径，项目链接和共享 CLI 会指向它。以下以 `$HOME/research-harness` 为例。已安装本机安装助手时，也可直接在目标目录说“用本机源码安装或升级 Research Harness，保留现有资料，做常规自检”。

```bash
source_dir="$HOME/research-harness"
cd "$HOME/my-project"
bash "$source_dir/tools/install.sh" --target all --scope project
"$source_dir/bin/rh" --project "$PWD" init
"$source_dir/bin/rh" --project "$PWD" doctor
```

- Python ≥ 3.9 和 Bash。若需 Git 版本追踪，请使用 Git 课题仓库。只有直接跨端调用才需要对应 CLI 和登录。Codex 自动桥接使用 `codex exec`（≥ 0.154.0）。
- 项目 `.agents/skills` 和 `.claude/skills` 为扁平软链。Codex 可能跳过项目外链接，因此项目另有 `.codex/skills/research-harness` 本地副本。校验清单在其上级目录。旧副本仅在完全匹配已知发布内容时迁移。遇到本地修改或链接冲突会保留并提示。
- 共享 `~/.local/bin/rh` 和 Agy 只读档案保留给其他项目使用。使用同一个安装源可以避免链接冲突。已用项目级安装时无需再装全局技能。
- **升级**时先更新可信的源码目录，再在每个需要更新的旧课题中重复上面的安装、自检和初始化步骤。重新打开助手会话并重启对应看板。已有课题不会因重复初始化重写研究记录或再次生成整理计划。
- **卸载**时在课题目录运行 `bash "$source_dir/tools/install.sh" --target all --scope project --uninstall`。仅清理受管且未修改的技能，保留研究产物和共享 CLI。全局安装与卸载见 `tools/install.sh --help`。

## 验收自检

```bash
rh doctor
```

```bash
rh doctor --live
```

```bash
cd "$source_dir" && python3 -m unittest discover -s tests -t .
```

- `rh doctor`：离线检查 Python、模型档位、agy/codex 版本与参数能力、只读 agent 档案、Skill 软链健康、看板端口；
- `rh doctor --live`：每个档位做一次真实的只读握手，确认模型 ID 可用、调用期间没有任何文件改动；
- `rh doctor --net`：探测 arXiv / OpenAlex / Semantic Scholar / DBLP / OpenReview / CrossRef 可达性。

完整的逐项验收步骤见 [`docs/ACCEPTANCE_CHECKLIST.md`](docs/ACCEPTANCE_CHECKLIST.md)。

## 快速开始

```bash
cd ~/my-project && rh init --title "small-lesion-seg"
```

- 空目录：直接生成结构；**已有内容**：建立结构并保留旧文件，有散落文件时生成 `research/ADOPTION_PLAN.md`，你看过后在终端执行 `rh init --apply-plan`（可 `--undo-adoption` 撤销）。
- 然后在 agy 或 codex 里说“开工”，Agent 会按 `research-copilot` Skill 先读你的笔记和方向、运行 `rh status`，告诉你当前阶段和下一步。
- 完整的对话式用法见 [《使用指南》](docs/USER_GUIDE.md)。

常用命令：

| 命令 | 作用 |
|---|---|
| `rh status` | 当前阶段、阻塞决策、进行中的任务、复盘债、下一步 |
| `rh next` · `rh why tree` | 提供下一步建议依据、查看追问分支与实验证据 |
| `rh handoff agy\|codex --goal … --about Q001` | 生成可复制的只读委托，交人转发 |
| `rh check` | 目录卫生与记录一致性 |
| `rh gate charter\|baseline <名>\|idea <I>\|method\|ledger` | 门禁检查 |
| `rh obs\|why\|hyp\|idea\|decide\|task new/list/show/set` | 研究记录 |
| `rh exp new/start/run/close/compare/list` | 实验账本 |
| `rh trail <ID>` | 证据链 |
| `rh call agy\|codex --tier … --prompt …` | 跨端调用（留档于 `.research/handoffs/`） |
| `rh referee --question … --claim-a … --claim-b …` | 分歧 → 裁判实验 |
| `rh lit search/pick/check/verify` | 三路检索与核验 |
| `rh web build/save-reply/ingest/followup/reading/mark` | 网页版 GPT 调研：任务包 → 人类信使 → 核验入库 → 阅读清单 |
| `rh consult build T003 [--to gemini\|claude\|agy]` | 请执笔方出方案：带研究员原话、全部约束和公开仓库链接的提示词 |
| `rh relay [C003] [--to …]` / `rh relay author agy` | 现在轮到谁、要转发的原话；换执笔方；设默认执笔方 |
| `rh consult letter C003 [--facts …]` | 退回信还没转发时按现行格式重写，补本地事实，审稿表态不变 |
| `rh relay rules [--for bounce] [--check 文件]` | 给执笔方手写消息时必须带上的东西（新对话自足、五路检索、本地事实、博弈空间），并检查手写稿 |
| `rh consult save/review/draft/check/show/list` | 带回回复（粘贴、`--from-branch`、`--inbox`）→ 审稿（分歧退回一次）→ 保留原话起草方案 → 收获核对事实 |
| `rh consult build T002 --results` | 请执笔方做本轮收获与小结，本地助手只核对事实 |
| `rh gradient list T001` | 汇总研究员、执笔方和本地助手的意外线索。加 `--pending` 查看待整理标记 |
| `rh hub setup/push/status/links` | 公开仓库：除数据外的研究记录和看板全文推上 GitHub，数据、图像、权重自动拦下 |
| `rh task story T001` · `rh look new/list` | 主线研究脉络（每轮原话、为什么、结果）· 请研究员看图（写清正常和反常的样子） |
| `rh atlas status/search/transfer/gaps/show/note/card/digest` | 顶会荣誉论文资产库（建库见 [`docs/ATLAS_PLAYBOOK.md`](docs/ATLAS_PLAYBOOK.md)） |
| `rh note add/list/done/pin` · `rh direction set/show` · `rh timeline` | 人类笔记 · 方向演化 · 研究时间线 |
| `rh cards add/search/link` · `rh drpack build/ingest` | 方法卡片库 · 旧版 Deep Research 任务包（新课题请用 `rh web`） |
| `rh dash [--read-only]` | 看板（人类可记笔记、批准、拍板） |

## 看板

```bash
rh dash --port 8765
```

默认只监听 127.0.0.1。在自己电脑上建立端口转发后浏览器打开 `http://127.0.0.1:8765`：

```bash
ssh -L 8765:127.0.0.1:8765 <服务器>
```

- **课题总览**。硬约束、研究漏斗、你标红的发现、待你处理的事。
- **发现与痛点**。⭐ 标红、🗑 删除（可恢复）、📝 批注、↑ 升为痛点；痛点的四条依据和你的判断。
- **研究日志**。查看方向、批准、决策、复盘与时间线。按 N 记笔记，关联相应记录。
- **追问与验证、证据链**。分支查看原预期、实际观察、两种解释、判据、复盘与下一问。可从想法追到检验实验。
- **实验对比**。筛选切片、排序指标、选择对比基准，进入单次实验查看记录和图表。
- **文献与调研、跨领域资产**。四路调研、AI 分级与人工否决、惯例与反例、查阅检索日志和共享库覆盖。
- **协作与交接**。生成本地委托，检查任务和显式跨端调用的记录。点击侧栏「指南」查看完整示例。

写入安全：每次启动生成随机令牌嵌在页面里，写请求必须带令牌、JSON、本机 Host 与同源；绑定到非本机地址或 `--read-only`（`RH_DASH_READONLY=1`）时全部写入关闭。
笔记追加写入 `research/notes/journal.jsonl` 并立即落盘，另生成可读的 `research/notes/HUMAN_NOTES.md`。

## 15 个 Skill

| Skill | 什么时候用 |
|---|---|
| `research-copilot` | 入口：人类说大白话时（开工、到哪了、我想做 X、记一下、方向变了）；新课题 intake 与乱目录接管 |
| `web-research` | 让网页版 GPT 广泛阅读 / 找 Baseline / 跨域借鉴 / 精读 / 撞车检查，人类当信使，回来逐篇核验 |
| `venue-atlas` | 从顶会荣誉论文里跨领域借鉴机制；建库与维护资产库 |
| `baseline-scout` | 选 2–3 个强 Baseline（不同方法家族） |
| `baseline-audit` | 复现 Baseline，三列配置对齐表，`rh gate baseline` |
| `explore` | 无假设探索：跑前写预期，按多个体检角度铺开小实验，深挖后记成发现（不带下一步） |
| `pain-gate` | 把研究员看中的发现补齐四条依据，交研究员判断是否立得住 |
| `diagnose-failures` | 对比失败和匹配的成功样本，追问隐含假设 → OBS / Q / H |
| `probe-loop` | 用最便宜的探针验证假设：假设 → 观察 → 归因 → 下一轮 |
| `lit-scout` | 三路检索、筛选、核验 |
| `method-cards` | 把论文拆成可复用的方法卡（痛点、假设、机制、失效条件） |
| `idea-gate` | Carbon 提 1–3 个 Idea × Astra 量表审稿 → 人类拍板 |
| `collision-rescue` | 疑似撞车：核验、证据覆盖矩阵、救援路线 |
| `method-design` | 递进式模块、闭环图、损失性质、减法消融计划 |
| `exp-ledger` | 所有实验的登记、运行、对比、复盘 |

每个 `SKILL.md` 只写流程和判据（细节按需展开），清单、量表与模板放在各自的 `references/`，分析脚本放在 `scripts/`。

## 模型档位

Skill 里只出现档位名，具体模型 ID 只在 [`config/models.yaml`](config/models.yaml) 或环境变量中：

| 档位 | 默认模型寻优 | effort |
|---|---|---|
| `agy_brain` | `model: auto`，按 `agy models` 匹配最新 Carbon | medium |
| `agy_coder` | `model: auto`，按 `agy models` 匹配最新 Neon | high |
| `agy_worker` | `model: auto`，按 `agy models` 匹配最新 Hydrogen（代理地区受限时自动回退 Neon） | xhigh |
| `codex_critic` | `model: auto`，按 `$CODEX_HOME` 自动匹配最新 Astra | xhigh |
| `codex_coder` | `model: auto`，按 `$CODEX_HOME` 自动匹配最新 Sol | xhigh |

覆盖顺序：命令行 `--model/--effort` > `RH_TIER_<档位>_MODEL` / `RH_TIER_<档位>_EFFORT` > 课题 `.research/models.yaml` > 仓库配置。
Codex 默认从本机模型目录选取各系列的最新版本。若 `rh doctor` 提示找不到匹配项，可先更新 Codex 的模型列表，或显式覆盖对应档位，例如 `export RH_TIER_CODEX_CRITIC_MODEL=<你的模型 ID>`。用 `rh doctor --live` 验证实际调用。

## 文献检索与隐私

- 默认数据源：arXiv、OpenAlex、Semantic Scholar、OpenReview（DBLP、CrossRef 可用 `--sources` 加上）。
- 可选环境变量：`S2_API_KEY`、`OPENALEX_API_KEY`；`RH_CONTACT_EMAIL`（只有你设置时才会作为 mailto 发给 OpenAlex / CrossRef）。
- 核验结果分三类：`verified` / `unverified`（确定不存在或不符，不得引用）/ `verify_pending`（被限流或拒绝，不等于假）。

## 其它环境变量

| 变量 | 作用 |
|---|---|
| `RH_AGY_BIN` / `RH_CODEX_BIN` | CLI 路径 |
| `RH_CARDS_HOME` | 方法卡片库位置（默认 `~/.research-cards`，跨课题共享） |
| `RH_ATLAS_HOME` | 顶会资产库位置（默认 `~/.research-atlas`，跨课题共享） |
| `RH_PLAYBOOK_HOME` | 本机通用经验库位置（默认 `~/.research-playbook`，跨课题共享） |
| `RH_DASH_READONLY` | 设为 1 时看板只读 |
| `OPENREVIEW_USERNAME` / `OPENREVIEW_PASSWORD`（或 `OPENREVIEW_TOKEN`） | 资产库从 OpenReview 采集 Oral/Spotlight 时使用，只从环境变量读取 |
| `RH_DASH_PORT` | 看板端口 |
| `RH_TOP_VENUES` | 追加顶会/顶刊识别规则 |
| `RH_AGY_AGENTS_DIR`、`RH_*_SKILLS_DIR` | 非默认的 agy agent / Skill 目录 |

## 仓库结构

```
bin/rh                      # CLI 启动器
rh/                         # 核心（标准库）：记录、账本、门禁、桥接、文献、网页调研、资产库、笔记、卡片、看板、doctor
config/models.yaml          # 逻辑档位
config/venues.json          # 方法借鉴白名单（顶会顶刊 + 大厂技术报告）
skills/<15 个>/             # SKILL.md + references/ + scripts/
playbook/                   # 经验库种子（体检角度、套路、修复、坑、协议），通用
packs/<领域>/               # 领域包：专有词、期刊、临床权威来源、领域经验；rh pack apply 装进课题
scripts/bridges/call_agy.py, call_codex.py, scripts/doctor.py, scripts/exp_ledger.py
agents/antigravity/rh-readonly.md     # agy 只读 agent 档案
mcp-servers/rh-bridge/      # 可选 MCP 封装（Claude Code 插件使用）
.claude-plugin/  .codex-plugin/  .agents/plugins/   # 插件清单
tools/install.sh            # 安装 / 卸载
tests/                      # unittest，外部 CLI 全部用 mock
docs/USER_GUIDE.md          # 给人看的使用指南（从这里开始）
docs/ATLAS_PLAYBOOK.md      # 资产库建库手册（给 Codex 执行）
docs/DESIGN_SOUL.md  docs/UI_RULES.md      # 设计灵魂与看板规则（改代码前必读）
docs/CODEX_TODO.md  docs/CODEX_REVIEW_PROMPT.md   # 0.3 历史任务，进展见 docs/REVIEW_NOTES.md
docs/ARCHITECTURE.md  docs/ACCEPTANCE_CHECKLIST.md
```

## 已知限制

- agy 的命令行参数仍在演进：本项目在调用前探测 `agy --help`，并允许在 `models.yaml` 中固定 `readonly_args` / `write_args`。需要测试真实服务并确认消耗模型额度时再跑 `rh doctor --live`。
- 插件清单（`.claude-plugin`、`.codex-plugin`、`.agents/plugins`）按公开文档编写；**推荐用 `tools/install.sh` 安装**，插件方式作为补充。
- 门禁只能检查“结构与证据是否齐全”，不能替代你对科学问题本身的判断。
- 资产库采集器（OpenReview、DBLP、MICCAI 索引）是按公开接口与页面结构编写的，未在每个服务器网络环境下实测；
  建库时按 [`docs/ATLAS_PLAYBOOK.md`](docs/ATLAS_PLAYBOOK.md) 逐步验证。paperlists 缺少部分会议年份的 Oral/Award 标记（例如 CVPR 2024），需要用官方页面或荣誉任务包补齐。

## 致谢

- 工程参考：[ARIS（Auto-claude-code-research-in-sleep）](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) 的插件封装、`codex exec` 桥接、扁平软链安装与反幻觉核验思路。本项目代码为重新实现。
- 方法论参考：公开的顶会经验复盘（强 Baseline 复现、从系统性失败出发、先验证假设再设计方法、做减法），
  对照来源与实现取舍见 [架构说明](docs/ARCHITECTURE.md)。

## 许可

MIT，见 [LICENSE](LICENSE)。
