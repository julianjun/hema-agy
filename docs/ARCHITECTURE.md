# Research Harness 架构设计（ARCHITECTURE）

课题目录同时承载研究问题、实验与人的决定。15 个 Skill 指导本地助手理解意图，一个标准库 CLI 负责持久化、检查与可选的跨端调度。看板与 CLI 共用一份记录。不同课题可以从惯例、疑问、异常、意外成功或评测矛盾起步。

### 工程参考与取舍

- [ARIS](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) 的插件封装、CLI 桥接与论文核验启发了安装和自动调用。保留默认手递委托，允许人类互换角色。
- [AI Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2) 的实验树启发了父子追问。这里每个分支要能追溯到来源，区别候选、实验结果和人类决定。允许保留反证。
- [autoresearch](https://github.com/karpathy/autoresearch) 的固定预算与实验记录启发了低成本探针。先固定可比条件和停止规则，也记录可能损害的切片与证据不足的结果。

以上是工程借鉴。作者复盘仅用于提问与设计，实际结论需要本课题自己的证据。具体例子见 [七种研究入口](../skills/research-copilot/references/research_taste.md)。

## 1. 设计原则（从真实顶会经验提炼，而非口号）

| 原则 | 来源（真实案例） | 在系统中的落地（可执行门禁） |
|---|---|---|
| 强 Baseline 先复现、绝不压低 | 何恺明组“前六个月先复现”“MAE 把 baseline 复现得比原文还好”；郭必扬：复现不上原文数字的数据集直接放弃 | `baseline-audit` + `rh gate baseline`：没有 `config_alignment.md`、未达容差、未经人类确认的适配改动 → 不得作为对比基准 |
| 痛点来自多 Baseline 的系统性失败 | HorusEye：多种去噪方法在同一数据上全部失效 → 追问 log-Poisson 假设 | `diagnose-failures`：切片诊断 → `OBS` 记录；≥2 个 Baseline 同切片失效 → 强制“隐含假设追问” |
| 先量化验证假设，再设计方法 | HorusEye 用 PCC/SCC/MI 量化“层内连续、层间不连续”；何恺明回到无雾图像库统计验证 Dark Channel | `H` 假设卡必须写“验证该假设的统计量”；`probe-loop` 先测假设再改模型 |
| 不信长期假设、尽早最小实验 | LatentLens：“never trust long-held assumptions… test simplest assumptions early” | Probe 默认最小成本：手工规则 / Oracle / 简单替换（郭必扬“人工构造什么，就让模型学什么”） |
| 用实验裁判，不靠辩论 | 邓明扬：“很多 research 问题并不是通过讨论就能得出答案…更重要的是去试” | Neon×Astra 分歧最多 2 轮，未决的事实性分歧自动转成裁判 Probe |
| 一到两个研究问题，不是五个 | AURORA：“one (or maybe two) clear research question… not five” | `project.md` 的 `research_questions` 最多 2 条，`rh gate charter` 检查 |
| 做减法、每条线都必要 | 陆伊炀：恺明“把不起作用的部分都去掉”“图上每一根线、表头每一个字都得是必要的” | `method-design`：每个模块必须 `addresses` 一个 OBS/H；强制逐模块移除消融 |
| 撞车不慌，矩阵拆解 | 网友案例：横向 query 生成 × 纵向特征聚合，标出已覆盖格 | `collision-rescue`：覆盖矩阵脚本；对他人工作的每个判断必须附原文证据，未读原文的格子不算“独有”；我们的主张只来自已过门禁（有诊断证据）的 Idea，防止“为空而填”的缝合 |
| 叙事升维 | HorusEye 从“一个去噪应用”升维到“可泛化的修复框架”；ProS 用熟悉任务（CDR）做跳板讲清 UCDR | `method-design` 的“迁移性洞察”字段与审稿人预检 |
| 实验必须先写目的、后写结论 | 郭必扬：“每次实验前先想清楚目的…结束后马上记录印证了什么” | `rh exp new` 必填 `--purpose`；`rh gate ledger` 统计“复盘债” |
| 掉点排查先只读 | 网友整合版：“先别修改任何现有代码…先告诉我你发现了什么” | Read-Only First：`call_codex` 审计/排查类调用强制 `read-only`，写权限需要已批准的 Task |

> 甄别说明：`原版整合版.md` 与 `网友1分享.txt` 中的经验（工程规范、prompt 习惯、矩阵拆解）只作为辅助参考；
> 门禁主要依据何恺明、郭必扬、方恺鹏、AURORA、LatentLens、HorusEye、邓明扬、陆伊炀这些有明确出处的复盘。
> 例如“空格即创新”的矩阵法本身容易导致缝合怪，所以本系统要求空格必须有诊断证据支撑。

---

## 2. 仓库目录（本项目自身）

```
bin/rh                     # 零依赖 CLI 启动器（软链到 ~/.local/bin/rh）
rh/                        # 纯 Python 标准库实现（≥3.9）
  yamlish.py               #   YAML 子集解析/输出（无 PyYAML 依赖）
  util.py                  #   路径、原子写、ID 分配、frontmatter、文件锁
  config.py                #   config/models.yaml + 环境变量覆盖 + 档位解析
  records.py               #   研究记录：OBS/Q/H/I/D/T 的创建、更新、追溯链（trail）
  inquiry.py               #   问题分支、只读建议和手递委托
  lit/survey.py            #   四路公开检索范围、任务包与覆盖统计
  ledger.py                #   实验账本 experiments/EXP-xxx
  workspace.py             #   init / adopt（接管已有乱目录）/ check（目录卫生）
  gates.py                 #   charter / baseline / idea / method / ledger 门禁
  status.py                #   rh status：当前阶段、阻塞决策、下一步建议
  bridges/                 #   call_agy / call_codex / handoff 契约
  lit/                     #   arXiv / Semantic Scholar / OpenAlex / DBLP / OpenReview / CrossRef 检索与核验
  cards.py                 #   方法卡片库 ~/.research-cards
  drpack.py                #   旧版 Deep Research 任务包（新流程用 webresearch.py）
  webresearch.py           #   网页版 GPT 调研：任务包 → 人类信使 → 回复解析 → 核验入库 → 阅读清单
  atlas/                   #   顶会荣誉论文资产库：SQLite+FTS5 存储、采集器（paperlists/OpenReview/DBLP/MICCAI）、词表
  notes.py                 #   人类笔记（追加式 journal.jsonl + HUMAN_NOTES.md）与方向演化（DIRECTION.md）
  timeline.py              #   研究时间线与实验故事卡
  dashboard/               #   http.server 后端 + 单文件前端
  doctor.py                #   环境自检
  templates/               #   课题脚手架模板（AGENTS.md、project.md、任务/假设模板）
  prompts/roles/           #   五个档位的角色卡（注入 handoff request）
config/models.yaml         # 逻辑档位 → CLI/模型/effort/默认权限
scripts/bridges/call_agy.py, call_codex.py   # 规范要求的桥接入口（薄封装 rh.bridges）
scripts/doctor.py, scripts/exp_ledger.py     # 规范要求的入口（薄封装）
mcp-servers/rh-bridge/     # 可选 MCP 薄封装（复用同一桥接核心）
agents/antigravity/        # agy 只读审阅 agent 配置（rh-readonly.md）
skills/<15 个技能>/        # SKILL.md + references/ + scripts/（自包含，无 ../）
.claude-plugin/ .codex-plugin/ .agents/plugins/   # 三端插件清单
tools/install.sh           # 扁平软链安装（受管 manifest）
tests/                     # unittest 全套（Mock CLI）
```

**为什么是 “CLI + Skill” 两层**：状态读写（账本、记录、门禁、桥接）必须是确定性的代码，
而不是让模型每次自由发挥；Skill 只负责“在什么时机、以什么标准、调用哪个命令、产出什么”。
Skill 内部的 `scripts/` 仅放与该技能强相关的纯分析脚本（如切片诊断、覆盖矩阵），保证独立安装零断链。

---

## 3. 课题目录（`rh init` 生成 / 接管）

```
<课题>/
  AGENTS.md  GEMINI.md  CLAUDE.md   # 受管区块（<!-- rh:begin --> … <!-- rh:end -->），不覆盖用户原有内容
  baselines/<name>/                 # 外部 Baseline 代码（只读；改动走 baselines/<name>.patches/ + 记录）
  src/  configs/  scripts/          # 本项目方法代码 / 声明式配置 / 训练评测诊断入口
  experiments/EXP-007-small-lesion-probe/
      meta.json  summary.md  config/  run.log  metrics.json  figures/
  research/
      project.md                    # 课题章程（领域、目标会议、≤2 个研究问题、数据、指标、算力）
      shared.md                     # 全局共识（精简，≤150 行，rh check 会警告）
      tasks/T003-xxx.md             # 单任务独立记忆 + 执行 Spec（锁定参数、写入范围、验收标准）
      observations/OBS-002-xxx.md   # 诊断出的现象（证据：EXP 与切片）
      hypotheses/H004-xxx.md        # 假设 → 最小验证 → 结果 → 归因 → 下一步
      ideas/I002-xxx.md             # Idea 卡（必须锚定 OBS/H；门禁判定）
      questions/Q001-xxx.md        # 追问、竞争解释、判据与父问题
      decisions/D005-xxx.md         # 需要人类拍板的决策（blocking 置顶）
      baselines/SCOUT.md, <name>/config_alignment.md, <name>/repro.md
      method/METHOD.md, framework.mmd, EXPERIMENT_PLAN.md
      lit/L003-xxx/{log.md,results.jsonl}, lit/cards.json, lit/deep_research/DR-001-xxx/DEEP_RESEARCH_BRIEF.md
      notes/legacy/                 # 接管时归档的旧笔记
  scratch/                          # 临时脚本（gitignore），禁止在根目录乱堆
  .research/                        # 机器状态：handoffs/、adoption 计划与回滚日志、锁、artifacts 注册表
```

**接管已有乱目录（adopt）**：在非空目录运行 `rh init` 时只做扫描和分类，写出 `research/ADOPTION_PLAN.md`（`--rescan` 重新扫描）；
人类确认后 `rh init --apply-plan` 才执行移动（git 仓库内用 `git mv`），每一步写入回滚日志，`rh init --undo-adoption` 可撤销。
**权重、数据、实验输出永不移动、永不删除**，只登记到 `.research/artifacts.json`；旧日志可 `rh exp import` 成 `legacy` 实验。

---

## 4. 研究证据链（Research Trail）数据模型

大部分研究记录使用 Markdown + YAML frontmatter，ID 自动递增并以文件锁串行分配。实验、网页任务、笔记和批准各自沿用原有格式。

```
N / WR / OBS / EXP → Q（可分支追问）→ H（可证伪假设）→ EXP（检验）→ 新的 Q
                       ↓                ↓
                    D（选择）      OBS/EXP + H + 最近工作 → I → 门禁 → METHOD → 主实验/消融
```

| 类型 | 关键字段（frontmatter） |
|---|---|
| `Q` | `sources`, `parent`, `route`, `expected`, `observed`, `explanation`, `rival`, `test`, `cost`, `answer`, `next`, `history` |
| `OBS` | `source_exps`, `baselines`, `slice`, `metric`, `effect`, `systematic`(≥2 baseline 同向失效), `confidence` |
| `H` | `statement`, `motivated_by`(Q/OBS/EXP/CARD), `assumption_challenged`, `test_statistic`, `status`(open/testing/supported/refuted/inconclusive/parked), `probes`(EXP), `next`(deepen/reverse/pivot/stop) |
| `I` | `pain`(OBS), `grounded_by`(H), `assumption`, `mechanism`, `abstraction`(去术语化数学描述), `why_naive_fails`, `transferable_insight`, `nearest_work`(CARD), `verdict`(pending/PURSUE/REFINE/PROBE/ABANDON), `equivalent_work` |
| `D` | `question`, `status`(open/decided/withdrawn), `blocking`, `options`, `recommendation`, `decided_option`, `decided_by` |
| `T` | `owner`(档位或 human), `status`, `write_scope`, `locked`(锁定参数), `acceptance`, `related` |
| `EXP`（meta.json） | `kind`(repro/diagnosis/probe/main/ablation/legacy), `purpose`(必填), `hypothesis`, `baseline`, `compare_to`, `status`(planned/running/succeeded/failed/lost/cancelled/imported), `command`, `params`, `config_snapshot`, `dataset`, `git`(commit/dirty/patch), `metrics.overall`/`metrics.slices`, `artifacts`, `conclusion`(verdict/observed/attribution/text/next) |

`rh trail I002` 打印完整证据链；看板“证据链”视图把它画出来——**任何时候都能回答“我们为什么做这个实验、为什么走到这个 Idea”**。

---

## 5. 15 个核心 Skill（职责正交）

| 阶段 | Skill | 主责档位 | 产物 | 门禁 |
|---|---|---|---|---|
| 0 | `research-copilot` | 任意（入口） | intake、方向记录、目录接管、结果优先的简明汇报；把大白话路由到其它 Skill | `rh gate charter`（探索期放宽） |
| 0–A | `web-research` | agy_brain（出题）+ 人类信使 | WR 任务包、papers.jsonl、READING_LIST.md、SUSPECTS.md、卡片 | 引用真伪核验 |
| 横向 | `venue-atlas` | agy_brain（借鉴）/ codex_coder（建库） | 资产库检索、借鉴候选、人类笔记与评分 | 荣誉档位只认官方底表 |
| 横向 | `exp-ledger` | codex_coder | EXP 记录、对比、复盘 | `rh gate ledger` |
| 横向 | `lit-scout` | agy_brain（抽象）+ 脚本 | 三路检索日志、核验结果 | `rh lit check` |
| 横向 | `method-cards` | agy_worker | 方法卡片（痛点/被挑战假设/数学抽象/失效条件/可迁移模块/复现评分） | 去重、核验状态 |
| A | `baseline-scout` | agy_brain + codex_critic | SCOUT.md（2–3 个强 Baseline 推荐）+ D 决策 | 代码健康度评分 |
| A | `baseline-audit` | codex_critic（只读）→ codex_coder | config_alignment.md、repro.md | `rh gate baseline` |
| B | `diagnose-failures` | codex_coder（脚本）+ agy_brain（追问） | 切片报告、Bad Case 画廊、OBS、假设追问 | 系统性失败 → 强制追问 |
| C | `probe-loop` | agy_brain（设计）+ codex_coder（执行） | H 卡循环、probe EXP；裁判 Probe | 每轮必须落盘 |
| D | `idea-gate` | agy_brain 提出 × codex_critic 审 | I 卡 verdict、审稿记录 | `rh gate idea` |
| D | `collision-rescue` | agy_brain + codex_critic | 覆盖矩阵、差异化切口 | 空格需证据支撑 |
| B′ | `explore` | agy_brain（盲探/透镜）+ codex_coder（执行） | explore EXP（带跑前预期与透镜）、F 发现、经验库条目 | 无预期不准登记；≥4 个透镜家族 |
| B″ | `pain-gate` | agy_brain + codex_coder | PAIN 卡：复现、场景与权威来源、简单修复实测、前人缺口、数学抽象 | `rh gate pain`（研究员判 standing） |
| E | `method-design` | agy_brain + codex_critic | METHOD.md（`pain:` + 每模块 `borrowed_from`）、framework.mmd、EXPERIMENT_PLAN.md | `rh gate method` |

每个 `SKILL.md` ≤ 400 行、< 4,500 tokens（测试强制），细节在各自 `references/`。

---

## 6. 双模型协作与 CLI 互调协议

### 6.1 档位（`config/models.yaml`，Skill 中只出现档位名）

| 档位 | CLI | 默认模型偏好（自动取本机最新，可被环境变量覆盖） | effort | 默认权限 |
|---|---|---|---|---|
| `agy_brain` | agy | Carbon（最新） | medium | read-only（plan） |
| `agy_coder` | agy | Neon（最新） | high | read-only；写权限需 `--task` 指向已批准任务 |
| `agy_worker` | agy | Hydrogen（最新，地区受限时自动回退 Neon） | xhigh | read-only（需要写卡片时显式 `--write`） |
| `codex_critic` | codex | Astra（最新） | xhigh | **永远 read-only** |
| `codex_coder` | codex | Sol（最新） | xhigh | read-only；写权限需 `--task` 指向已批准任务 |

覆盖顺序：命令行 `--model/--effort` > 环境变量 `RH_TIER_<TIER>_MODEL/EFFORT` > 课题 `.research/models.yaml` > 仓库 `config/models.yaml`。

### 6.2 手递与显式调用

默认 `rh handoff agy|codex --goal "…" --about Q001` 打印只读委托。附带 `--task` 时验证任务状态、当前范围、批准日志与阻塞决策，仍然只输出文字。看板用 `/api/brief` 获取只读模板，目标在浏览器填写。转交回复由助手按来源写入对应日志。只有显式要求时才实际调用另一端。

```
rh call agy   --tier agy_brain    --prompt-file req.md [--files a b] [--task T003] [--resume <handoff>]
rh call codex --tier codex_critic --prompt "..." --purpose audit
rh call codex --tier codex_coder  --task T005 --write          # 写权限：任务须 status=approved 且声明 write_scope
```

- agy：优先 `--input-format stream-json --output-format stream-json`（长提示走 stdin，避开 argv 长度限制），
  否则回退 `-p … --output-format json`；只读时优先 `--agent rh-readonly`（工具受限的 agent 档案，`tools/install.sh` 安装），
  未安装时回退 `--mode plan`，并在支持时加 `--sandbox`（均按 `agy --help` 能力探测）；调用前后快照对比，任何改动都记为越界。
- codex：`codex exec --json --skip-git-repo-check -m <model> -c model_reasoning_effort="xhigh" --sandbox <mode> --output-last-message <path> -`；
  版本探测 `codex --version`（要求 ≥ 0.154.0，**不依赖已移除的 `codex mcp-server`**）；续接用 `codex exec resume <thread>` 并通过 `-c sandbox_mode=` 重申沙箱。
- 超时：杀整个进程组；状态 `timeout`，不自动重试。错误降级：CLI 缺失 / 鉴权失败 / 模型不可用 → `status=unavailable`，
  返回码 3，记录 `REVIEW_UNAVAILABLE` 后让人类选择重试或自审，**绝不伪造对方意见**。

### 6.3 Handoff 契约（`.research/handoffs/<id>/`）

| 文件 | 内容 |
|---|---|
| `request.md` | 角色卡 + 边界 + 任务 Spec + 用户提示（原样发送的完整提示） |
| `context_manifest.json` | 引用文件（路径、sha256、大小）、任务 ID、目的、调用方 |
| `response.md` | 最终回答；若末尾含 ```json 块则另存 `response.json` |
| `meta.json` | 档位、CLI 版本、解析后的模型、effort、沙箱、argv（不含提示）、起止时间、退出码、状态、thread/conversation id、`changed_files`、`scope_violations` |

### 6.4 Read-Only First（防坑硬约束）

1. `--purpose` 为 `audit|debug|repro|review|diagnose|critique` 时一律只读，带 `--write` 直接拒绝（先出《配置与假设差异清单》，确认后以 `--purpose implement` 再申请）；
   档位 `codex_critic` 为 `write_forbidden`，任何情况下都不能写。
2. 写权限必须 `--task T…`：任务 `status: approved`、`write_scope` 非空，且 `.research/approvals.jsonl` 中有人类在终端 `rh task approve` 留下的批准记录；
   批准后若 `write_scope` 被扩大，写权限被拒绝（必须重新批准）。
3. 调用前后做快照（git 仓库用 `git status`，否则用 mtime）得到 `changed_files`，范围外或只读期间的改动记为 `scope_violations` 并返回码 4，提醒人类审查。

### 6.5 分歧裁判

Neon 提出 → Astra 结构化审稿（fatal/major/minor + 证据 + 等价工作）→ Neon 逐条接受/反驳 → 仍有事实性分歧 →
`rh referee` 生成最小可证伪 Probe（H + 计划中的 EXP），由实验结果裁决。Astra 的 `ABANDON` 必须给出**已核验**的等价已发表工作。正式决定按对应 I 检查人类日志与选项。

---

## 7. 实验账本与看板

- `rh exp new/run/start/refresh/metrics/close/list/show/compare/import`：
  运行包装不侵入训练代码（注入 `RH_EXP_ID`/`RH_EXP_DIR`，脚本可选写 `metrics.json`）；`--detach` 后台运行，
  进程消失且无退出码 → `lost`（服务器断连重启后可识别）。`compare` 先比较**生效参数**差异，再比较指标——掉点排查第一步。
- 看板 `rh dash` 绑定 127.0.0.1。总览从活动实验中选择重点结果，默认不调用建议生成器。离线图表仅使用经过格式校验的摘要数值。已登记的本地 HTML 报告在独立沙箱中打开。
- `rh/collection.py` 负责展示覆盖、整理和实验生命周期。展示编辑保存在实验内的 `reader.json`。归档在加锁和预检后移动到 `.research/recycle/experiments/`。编号上限独立保存在 `.research/exp-sequence`。实验删除限定在逐项确认过的目录内，不追踪外部产物。归纳等记录采用可恢复的列表过滤。人类笔记沿用追加日志。
- 聊天和看板共用派活入口。`rh/planning.py` 读取本地取证材料，核查原文摘录、书目、版本信息和反馈次数。可读方案与任务日志分别承载简短理由和取证明细。页面批准绑定已展示的方案版本和范围。登记与执行关联实验时重新核对批准状态。
- **人类写入通道**（笔记、方向、任务批准、决策拍板、保存回复、生成任务包、阅读状态）：每次启动生成随机令牌嵌入页面，
  写请求必须带 `X-RH-Token`、`Content-Type: application/json`、本机 Host，Origin 若存在必须同源、`Sec-Fetch-Site` 必须 same-origin/none；
  绑定非本机地址或 `--read-only`/`RH_DASH_READONLY=1` 时全部关闭。批准与拍板经 `records.approve_task/resolve_decision`，
  与终端命令写同一份审批日志（`via=dashboard`）。这能防误操作和跨站请求，不能防同机上蓄意读取页面令牌的程序；Agent 由规则禁止调用。
  读取文件仍走白名单（experiments/、research/、.research/handoffs/）+ 路径穿越防护 + 大小上限；PUT/DELETE/PATCH 一律 405。
- 人类笔记：`research/notes/journal.jsonl` 追加式事件日志（add/edit/done/reopen/delete/pin/unpin），文件锁 + fsync，
  末行损坏时新记录另起一行；折叠后渲染 `HUMAN_NOTES.md`；方向类笔记同步到 `DIRECTION.md` 与 project.md 的 `current_direction`。

---

## 8. 文献：三路防偷懒检索

| 路线 | 目的 | 最低覆盖（`rh lit check`） |
|---|---|---|
| `same-track` | 同赛道最新 Baseline 与经典 | 至少 1 次检索（缺失 → FAIL） |
| `failure` | 出现同类失败现象/痛点的文献（可跨任务） | 至少 1 次检索；未用 `--obs` 关联诊断记录会警告 |
| `cross-domain` | 去术语化数学/机制抽象后的跨领域检索 | 必须写 `--abstraction`（≥10 字），查询残留领域术语会警告；少于 2 种抽象 → WARN |

另外：有效数据源 < 2 → FAIL；不同查询 < 3 → WARN；检索了没筛选（`rh lit pick`）→ WARN。
`rh gate idea` 中，覆盖检查的 FAIL 对 PURSUE 是硬失败，对其它判定是警告。

### 8.1 网页版 GPT 调研（`rh web`）

首轮 `survey` 只提交公开问题、范围、去重标题和查证契约。网页端按领域、相同约束、邻域和通用证据四路查证，按实际阅读深度和原文位置记录。任务包有短提示、附件和可整段复制的完整版。保存原始回复后，`ingest` 核对书目，记录各路返回及核验数量。默认新版首轮通过核验的新条目进入待选，旧包沿用既有政策。阅读清单和惯例索引按保留档更新。书目核验、阅读深度和主张证据分别判断。

课题在 `research/lit/venue_policy.json` 开启 `auto_keep_top` 后，普通文献统一检查独立书目匹配、正式来源与轨道。仅靠 IF、CCF 标签、名称片段或网页端自报不足以自动保留。已有记录由 `rh lit triage auto` 预览，`--apply` 只处理尚无人裁决的系统待选项。自动条目标为 `by=pipeline` 和 `decision_source=auto_accept`。跨领域包的隔离检查先执行，普通调研包不向荣誉库写入条目。

具体模式和字段见 [调查任务要求](../skills/web-research/references/survey.md)。阅读阶段表示已积累资料，识别已核验的完整或部分保留记录、历史清单或本地检索覆盖。进展提示不能证明覆盖充分。

### 8.2 顶会荣誉论文资产库（`rh atlas`）

`$RH_ATLAS_HOME/atlas.db`（SQLite，WAL；FTS5 porter 分词，不可用时退化为 Python BM25），跨课题共享。
表：papers（venue/year/tier/摘要/领域与机制标签/来源）、digests（去术语化摘要卡）、notes（人类笔记与 1–5 评分）、harvests。
底表来自 paperlists、OpenReview、MICCAI 开放获取索引、DBLP；荣誉档位来自官方页面 CSV 或 GPT 荣誉任务包——
后者只能升级底表中已存在的论文，底表为空的格子须先通过标题核验，其余写入 SUSPECTS.md。
检索：`search`（FTS + 档位加权 + 人类评分加权）、`transfer`（默认排除本领域、只看荣誉论文）、`gaps`（他域常用、本域罕见的机制及趋势）。
不存 PDF；Agent 永远先检索十几条再按需展开一篇。建库步骤见 `docs/ATLAS_PLAYBOOK.md`。

结果统一去重（DOI/arXiv/规范化标题），标注会议档次（OpenAlex `listed_in`、内置会议表）、
Oral/Spotlight（OpenReview `venue` 字段；未知就是 `unknown`，**不编造**）、Workshop 自动降权。
核验：404/0 结果/arXiv 号与标题不符，或两个确定性来源都找不到相近标题 → `unverified`；
406/408/429/5xx/网络错误/401/403/反爬页 → `verify_pending`（不误判幻觉）；unverified ≥ 20% → BLOCKED。

## 9. 0.2 版的兼容性与数据流

按一次真实对话分四层实现。旧课题原地兼容，历史实验、批准和论文不批量改写。

1. 调研前由本地 Agent 从人话提炼公开中性检索范围，网页端沿领域、同协议、近邻、通用四路取证。每篇带惯例与例外。新 survey 经核验后按课题政策分流，默认由研究者筛选，已有准入决定受保护。
2. 用 research/questions/Q*.md 记录一条可区分的追问，复用原有记录、锁与引用。允许同源多分支，记录预期、反常处、竞争解释、最小检验、成本和父问题。用现有 D 记录选择。H 经 motivated_by 指回 Q，EXP 指回 H。复盘分离观测与归因，反证保留，支持递归追问与回溯。
3. rh next 和 rh handoff 只读现有状态，给本地 Agent 提供建议依据与可复制委托，不发起模型、批准或实验。真实跨端执行仍走显式 rh call。
4. 看板从相同文件派生当前关注、问题分支、实验复盘和笔记，沿用本地人类写入通道。项目技能副本做来源比对，保护本地修改。测试使用隔离目录、合成记录和 Mock，不动真实研究数据。

## 10. 0.3 版：研究漏斗（设计理由见 `docs/DESIGN_SOUL.md`）

```
硬约束 ─▶ 资料 ─▶ 探索 ─▶ 发现 ─▶ 痛点 ─▶ 方法
```

| 站点 | 存储 | 写入者 | 关键检查 |
|---|---|---|---|
| 硬约束 | `research/constraints.json` → 渲染 `research/CONSTRAINTS.md` | 人或 AI 加；只有人撤销（`require_human` / 看板） | 可公开的条目自动注入网页任务包；`rh handoff` 带上 |
| 资料 | `research/lit/`（library/inbox/rejected + `DOUBTS.md`） | AI 分级（`rh lit triage ai`），人只看 `ask_human` | ask_human ≤ max(3, 10%)；人类决定永不被 AI 覆盖；`--known` 召回率 < 0.7 告警 |
| 探索 | `experiments/EXP-*/meta.json` 的 `expectation{text,at}`、`lens` | AI | `kind=explore` 无 `--expect` 拒绝登记 |
| 发现 | `research/findings/F*.md` | AI 只能新建；NO_NEXT 字段被拒 | 与已删除发现相似（difflib ≥ 0.75）需 `--despite-dismissed` |
| 人的整理 | `.research/curation.jsonl`（只追加）→ 渲染 `research/HUMAN_FOCUS.md` | **只有人**：star/unstar/dismiss/restore/note/promote/judge | CLI 走 `require_human`，看板走令牌 + 同源 |
| 痛点 | `research/pains/PAIN-*.md` | AI 补证据（scenario/fix/prior/harm/abstraction） | 四条标准 + 研究员 `judge=standing` 记录（文件里的 verdict 不算数） |
| 方法 | `research/method/METHOD.md` | AI | `pain:` 通过 `rh gate pain`；每模块 `borrowed_from` 过白名单（`config/venues.json`） |

经验库三层：`playbook/entries`（随插件发布）→ `$RH_PLAYBOOK_HOME`（默认 `~/.research-playbook/entries`，本机跨课题）→ `research/playbook`（本课题）。
领域包 `packs/<name>/pack.json` 声明 `leak_terms`、`venues`、`docs`、`depends_on`；`rh pack apply` 把领域经验、文档和期刊准入写入课题（`research/packs/`、`research/lit/venue_policy.json`、`.research/packs.json`）。
`tests/test_soul.py` 扫描 packs 之外的所有通用文件，确保领域词不泄漏到通用层。

### 10.1 让人读懂每一轮，网页顾问参与定方向

| 机制 | 存储 | 关键检查 |
|---|---|---|
| 大白话方案卡 | 方案 `review.outline.branches[].runs[]` 的 `plain/why/steps/look_for/lane/cost/from_advisor/changes`，顶层 `glossary`，`selection.lanes` | `rh/readable.py`：新提交必填，旧方案照常读取；英文词须有解释；首轮不能有 gradient；三项以上不能全是 gradient |
| 网页顾问 | `research/consult/C*/`：`consult.json`、`PROMPT.md`、`replies/`、`FOLLOWUP-*.md`、`review.json` | `rh/consult.py`：提示词只含研究员原话、公开约束和压缩脉络；回复按 D/E 编号解析、合并并查偷懒；每条必须表态，分歧生成非阻塞 D 记录；`check_plan` 让采纳项进方案、未裁决和暂缓项不进 |
| 研究脉络 | 不落盘，从任务、实验、笔记、发现、顾问和看图回答派生 | `rh/story.py`：排除派活自动回显的笔记，只引用活动证据 |
| 请人看图 | `research/looks/LOOK-*.json`，回答只追加到 `.research/look_answers.jsonl` | `rh/looks.py`：图须在实验目录内；回答只能由人在看板或独立终端给出 |

严谨分轻重、执笔方与本地助手的接力分工和公开仓库的理由见 `docs/DESIGN_SOUL.md` ⑪⑫⑬。

### 结果解读与主线线索

`rh consult build T002 --results` 使用独立的结果格式。指定主线时只取最近有结果的轮次。实验输入来自活动账本和看板可读摘要，汇总表排除文件路径。提示词生成和复制均过滤重复出现的私有约束及常见本地路径，研究员仍需核对自由文字。普通方案回复的检索次数是不同查询记录数，无法证明顾问实际发起搜索。

`rh/gradients.py` 校验顾问包、轮次、全套实验编号和摘要指纹，在顾问包的锁内一次写入整份解读。相同内容可重贴，不覆盖其他解读。方案审阅不读取结果包。看板通过实验编号关联显示，不写实验目录。结果包涉及的实验退出活动范围时，整份跨实验解读退出日常视图，避免其他条目反向透露该实验。

研究员笔记与交给本地助手的标记单独保存在 `research/gradients/`。每个标记保留最初提示与后续归纳。看板、命令行和研究脉络按主线和轮次汇总，并明确区分来源。标记通过 `rh status` 交接，不启动后台模型。
