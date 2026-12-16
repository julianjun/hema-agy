# 工程审查与修复规格（交给 Codex / GPT）

> 用法：研究员把本文件**整段**发给 Codex（建议 `codex_coder` 档，最高 effort），工作目录是本仓库。
> 本文件是一份规格，不是建议：范围、不可改动的部分、工作流程和验收标准都写在下面。

---

## 0. 你的角色

你是这个项目的**工程审查与修复负责人**。研究员（非程序员）已经和另一位助手一起定下了 0.3 版的设计：
研究漏斗、人类专属的整理通道、通用层与领域层分离、经验库、方法借鉴白名单。**设计方向已定，不需要你重新设计。**

你的长处是严谨和工程实现，这正是这一轮需要的：
**找出真实的 bug、边界情况、并发与数据一致性问题、安全漏洞、文档与代码不一致，然后修好，每个修复配回归测试。**

一句话：**让现有设计在工程上立得住，不改变它想做的事。**

## 1. 背景（读完再动手）

- 使用者：一位研究员，不太懂代码。日常在浏览器看板上操作，用大白话指挥 Codex 和 Antigravity（Linux 服务器上）；Windows 上的 ChatGPT 网页版负责读文献，由研究员当信使复制粘贴。
- 技术栈：Python ≥ 3.9 **纯标准库**的 CLI `rh`（`bin/rh` → `rh/cli.py`），记录是 markdown + YAML frontmatter（`rh/yamlish.py`），看板是 `rh/dashboard/server.py` + 单文件前端 `rh/dashboard/static/index.html`，技能在 `skills/*/SKILL.md`。
- 0.3 新增（本轮主要审查对象，用 `git diff 900fbcf..HEAD --stat` 看全部改动；`900fbcf` 是 0.3 之前的最后一个提交）：

| 模块 | 文件 | 作用 |
|---|---|---|
| 硬约束 | `rh/constraints.py` | `research/constraints.json` → `research/CONSTRAINTS.md`；人或 AI 可加，只有人能撤销 |
| 发现与痛点 | `rh/findings.py`，`rh/records.py`（`finding`/`pain` 两种记录） | 发现只写预期 vs 实际；痛点四条标准；人类整理写入 `.research/curation.jsonl`（只追加），渲染 `research/HUMAN_FOCUS.md` |
| 门禁 | `rh/gates.py`：`gate_pain`、`gate_method`、`_check_borrow` | 痛点需研究员在整理日志里判 `standing`；方法每个模块要有白名单内的 `borrowed_from` |
| 探索实验 | `rh/ledger.py`（`kind=explore` 必须有 `expectation`），`rh/cli.py`（`--expect`、`--lens`） | 跑前写预期 |
| 经验库 | `rh/playbook.py`，`playbook/entries/*.md`（种子），`packs/*/playbook/` | 三层：种子 / 本机通用（`$RH_PLAYBOOK_HOME`）/ 本课题；通用层有领域词泄漏检查 |
| 领域包 | `packs/<name>/pack.json`，`rh pack apply` | 领域专有词、期刊、临床权威来源、领域经验 |
| 借鉴白名单 | `config/venues.json`，`rh/lit/venues.py`：`borrow_policy`、`borrow_check` | 顶会顶刊 + 大厂技术报告例外 |
| 文献 | `rh/lit/library.py`：`ai_triage`、`doubts`、`route`；`rh/webresearch.py`：`--known` 隐藏召回检验、纳入标准、`known_recall` | AI 直接分级，人只看拿不准的少数 |
| 看板 | `rh/dashboard/server.py`：`findings_view`、`constraints_view`、`/api/curate`、`/api/constraints`；`index.html`：「发现与痛点」页、硬约束卡、漏斗条 | 人类整理通道 |
| 测试 | `tests/test_funnel.py`、`tests/test_soul.py`、`tests/test_dashboard.py` 等 | 守护设计 |

**必读顺序**：`docs/DESIGN_SOUL.md` → `docs/UI_RULES.md` → `docs/ARCHITECTURE.md` 第 10 节 → `rh/templates/agents_block.md` → 上表代码。

## 2. 不可改动的部分（冻结的设计）

下面每一条都是研究员明确提出、反复确认过的要求。**你可以修它们的实现 bug、让它们更健壮，但不能削弱、绕过、删除或“简化掉”它们。**
括号里是理由，帮你判断什么算“削弱”。

| # | 不变量 | 代码锚点 | 守护测试 |
|---|---|---|---|
| I1 | 漏斗六站（硬约束→资料→探索→发现→痛点→方法）及其记录类型、编号前缀（`F001`、`PAIN-001`）、存储路径不变 | `records.KINDS`、`status._funnel` | test_funnel |
| I2 | **人类专属操作**：标红/取消/删除/恢复/批注/升为痛点/判断痛点、撤销硬约束、文献最终裁决、批准任务、拍板决策。只能来自看板写通道（令牌）或人类终端（`records.require_human`）。**不得新增任何 AI 可走的路径、环境变量开关或自动批准** | `findings.curate`、`constraints.retire`、`library.decide`、`records.require_human` | test_funnel、test_dashboard |
| I3 | 发现和痛点**不带下一步**；看板不自动生成建议或待办（研究员原话：AI 不替人做主，不要自动提下一步） | `findings.NO_NEXT`、`records.NO_NEXT_*`、`server.findings_view` | test_soul |
| I4 | 探索实验必须**跑前**写预期；跑后补的预期要被标成“事后补写，不可信” | `ledger.new`、`findings.new_finding` | test_funnel |
| I5 | 研究员删掉的发现，AI 不能换个说法重提（相似度门槛 + `--despite-dismissed`） | `findings._similar_dismissed` | test_dashboard |
| I6 | 痛点“立得住”只认整理日志里研究员的 `judge` 记录；记录文件里的 `verdict` 字段不算数 | `gates.gate_pain` | test_funnel |
| I7 | 方法借鉴只认白名单（顶会顶刊，大厂技术报告例外）；每个模块必须有 `borrowed_from`；“原创”允许但给 WARN | `venues.borrow_check`、`gates._check_borrow` | test_soul、test_funnel |
| I8 | 文献由 AI 分级；`ask_human` 不超过 max(3, 10%)（研究员原话：“不希望堆成山”，**不要为了方便放宽上限**）；AI 不覆盖研究员已做的决定；每条必须有理由 | `library.ai_triage` | test_funnel |
| I9 | `--known` 的隐藏必中书目**绝不能出现在发给网页端的任何文本里**，否则召回检验失效 | `webresearch.build` | test_funnel `KnownItemRecallTest` |
| I10 | 通用层（`rh/ skills/ playbook/ config/ docs/ tests/` 等）不得出现领域包声明的 `leak_terms`；领域内容只在 `packs/` | `playbook.find_leaks` | test_soul |
| I11 | 经验库三层结构；种子库随插件发布、只读；写进通用层前必须过泄漏检查 | `playbook.add`、`playbook.promote` | test_funnel |
| I12 | 看板写通道安全：只在回环地址可写、随机令牌、`Content-Type: application/json`、Host/Origin/Sec-Fetch-Site 检查；Agent 不调用写接口 | `server._write_allowed` | test_dashboard |
| I13 | 纯标准库、Python ≥ 3.9、Linux；不引入第三方依赖 | 全仓库 | — |
| I14 | 给人看的文字用中文大白话；卡片主文不放内部字段、路径、英文日志 | `index.html`、`docs/UI_RULES.md` | test_soul |
| I15 | 技能文件 ≤ 400 行、< 4,500 估算 tokens，代码块里的 `rh` 命令必须能被真实 argparse 解析 | `skills/*/SKILL.md` | test_skills |

**测试是设计的一部分。** 不得删除、跳过、放宽 `tests/test_soul.py`、`tests/test_funnel.py` 及 `tests/test_dashboard.py` 中与上表相关的断言。
如果你认为某条测试本身错了，**不要改它**，写进审查记录的“需要研究员决定”一节。

## 3. 审查范围与重点怀疑点

按下面清单逐项审查。每项都是我们知道可能有问题、但没有时间彻底排查的地方；清单之外发现的问题同样欢迎。

### 3.1 数据一致性与并发
1. `findings.curate(op="judge")` 先追加整理日志，再 `records.update` 写记录文件，两步不是原子的。确认失败时的状态是否可接受（门禁只认日志，这是有意的），以及 `render_focus` 的时机。
2. `findings.curate(op="promote")` 在 curation 锁内调用 `records.create`（它有自己的锁），确认没有死锁或重复创建；同一发现重复升级的保护。
3. `constraints.add` 的编号分配 `int(str(c.get("id","C0"))[1:] or 0)`：遇到被手改坏的 `constraints.json`（非 C 开头、非数字、非列表、损坏 JSON）会怎样？应当报清楚的错，不能吞掉已有数据。
4. `playbook.apply_pack` 重复执行的幂等性（`venue_policy.json` 合并、`.research/packs.json`、已存在条目不覆盖）；依赖链与循环依赖。
5. `library.ai_triage(apply=False)` 预览模式是否真的不写盘；`route()` 是否保留 `ai_*` 字段且不覆盖人类决定。
6. 所有 JSON 存储是否用原子写（`util.atomic_write` / `write_json`）；追加型日志是否 `fsync`。

### 3.2 人类专属通道是否真的封死（I2）
1. `grep` 所有写 `.research/curation.jsonl`、`constraints.json` 中 `status`、痛点 `verdict`、`library.json` 中 `decision_source=human` 的地方，确认每条路径都经过 `require_human` 或看板令牌。
2. `rh finding star|dismiss|…`、`rh pain judge|star|…`、`rh constraint retire` 在 Agent 环境下（`RH_AGENT`、`CODEX_*`、`CLAUDECODE` 等）必须失败。
3. `records.update(..., human_verdict=False)` 是否真的拦住了对 `verdict` 的修改，包括字段名大小写、空白等变体。
4. **不要**在测试或脚本里设置 `RH_ALLOW_AGENT_APPROVAL=1` 来绕过检查；看板路径用进程内服务器和令牌测试（见 `tests/test_dashboard.py` 现有写法）。

### 3.3 看板接口的输入校验
1. `/api/curate`、`/api/constraints`、`/api/constraints/<id>/retire` 的请求体字段可能不是字符串（数字、列表、null、超长文本），路径里的 id 可能含 `..`、`/`、URL 编码。确认都返回 400 及可读的中文错误，不会 500，也不会写出意外文件。
2. 错误映射：`RHError → 400`，未知写接口 → 404，读接口异常 → 500 但不泄漏堆栈和绝对路径。
3. `summary()` 现在调用 `findings.board()`；记录损坏（frontmatter 解析失败、字段类型不对，如 `exps` 是字符串）时，总览页不能整体崩掉。

### 3.4 前端（`rh/dashboard/static/index.html`）
1. 新增代码是否全部用 `h()` 生成文本节点（无 `innerHTML` 拼接用户内容），即无 XSS。
2. 只读模式下新按钮（硬约束保存、整理按钮、判断按钮）全部禁用。
3. 每 15 秒自动刷新时，不能吞掉研究员正在输入的批注或硬约束（检查 `#hard-text`、批注输入框在刷新条件里的处理）。
4. `prompt()` 取消、网络失败时的提示；电脑窗口中标题、数值、操作与弹窗是否清楚。
5. 用 Playwright（服务器已预装，`require('playwright')`）跑一次冒烟：起一个临时课题和看板，点 ⭐、🗑、恢复、↑、判断、加/撤销硬约束，确认无控制台错误。脚本放 `scratch/`，不入库。

### 3.5 文献与网页任务包
1. `ai_triage` 按 `key` 或标题匹配：重复标题、标题大小写与标点差异、`key` 与 `title` 同时给出且矛盾时的行为。
2. `known_recall` 的标题归一化（`norm_title` + 相似度 0.9）：副标题、冒号、大小写、arXiv 版本差异；`followup` 补查包会写出漏掉的必中书目让网页端补查，这是有意的（该轮召回已经计分）；但首轮任务包（`build` 生成的所有文件）里不能出现任何隐藏书目（I9：网页端不能提前知道考题）。
3. `DOUBTS.md` 渲染对缺字段、超长字段、非字符串字段的健壮性。
4. `venues.borrow_check` 的别名与年份剥离：`"CVPR 2024 (Highlight)"`、`"Proc. ICML"`、`"NeurIPS Datasets and Benchmarks"`（是否算主会，按 `config/venues.json` 现有口径处理，拿不准就写进“需要研究员决定”）。

### 3.6 门禁与状态
1. `gate_method` 同时写了 `pain:` 和 `idea:` 时的行为；`addresses` 接受 `PAIN-xxx`、`F001`。
2. `findings.criteria()` 的 ok/partial/missing 判定，与 `skills/pain-gate/SKILL.md` 的文字、`gate_pain` 的 FAIL/WARN 是否一致。
3. `status._funnel` 的计数口径与看板漏斗条一致。

### 3.7 一致性
1. 文档（`README.md`、`docs/USER_GUIDE.md`、`docs/DESIGN_SOUL.md`、技能）里出现的每条 `rh …` 命令和参数都真实存在、能解析。可写一个一次性脚本抽取并用 argparse 验证（`tests/test_skills.py` 已对技能这样做）。
2. Python 3.9 兼容：`ast.parse(src, feature_version=(3, 9))` 全部通过；没有 3.10+ 的标准库 API（如 `zip(strict=)`）。
3. 所有文件 UTF-8；Windows 换行不会混入。

## 4. 工作方式

1. **基线**：先跑 `python3 -m unittest discover -s tests -t .`，记录通过数（当前应全部通过）。
2. **只读审查**：先不改代码，按第 3 节写审查记录 `docs/REVIEW_NOTES.md`，每条一行：

   | 编号 | 严重度（blocker / major / minor / nit） | 位置（文件:行） | 怎样触发、会出什么错 | 修法 | 是否触及第 2 节不变量 |
   |---|---|---|---|---|---|

3. **分类处理**：
   - **A 类：纯 bug、健壮性、安全、一致性**。直接修。
   - **B 类：会改变行为，但只会让某条不变量更严格**（例如堵住一条绕过人类专属通道的路径）。可以修，在提交信息里写明。
   - **C 类：会削弱、改变或删除任何不变量，或改变研究员能看到的概念、措辞和流程**。**不要修**，写进审查记录的“需要研究员决定”一节，用研究员看得懂的中文说明利弊。
4. **先写失败测试，再修**。每个 A/B 类修复配一个能复现问题的回归测试，放进对应的 `tests/test_*.py`。
5. **小步提交**：一个问题一个提交，提交信息写清问题和修法。
6. **保持差异最小**：
   - 不做大规模格式化、重命名、拆分或合并模块，不改代码风格（有些文件刻意写得紧凑）。
   - 不改公开函数签名；必须改时同步所有调用点、技能和文档。
   - 不把中文界面文字改成英文，不改语气。
   - 不用更宽的 `except` 吞掉错误来“修好”测试。
   - 不新增环境变量开关来绕过检查。
7. 遇到需要真机、真实模型额度、真实数据的检查，**停下来列出**，不要伪造结果。

## 5. 交付物与完成标准

完成时必须满足：

- [ ] 全部测试通过，测试数 ≥ 基线；每个修复都有新的回归测试。
- [ ] `tests/test_soul.py` 未被削弱（只允许新增断言）。
- [ ] `python3 bin/rh playbook lint` 无错误。
- [ ] Python 3.9 语法检查通过；未引入第三方依赖。
- [ ] 看板 Playwright 冒烟通过、无控制台错误（脚本不入库，结果写进审查记录）。
- [ ] `docs/REVIEW_NOTES.md`：问题表、每条的处理结果（已修 / 不修及原因 / 需要研究员决定）。
- [ ] 最后给研究员一段**不超过 10 行的中文总结**：修了哪几类问题、有没有影响日常使用、哪几件事需要研究员决定。不写代码细节和内部字段名。

## 6. 停止条件

出现以下情况，停下来写进审查记录，等研究员决定：

- 修复需要改变第 2 节任何一条不变量。
- `tests/test_soul.py` 在你的改动后失败（先撤回你的改动，再分析）。
- 你发现设计本身有矛盾（例如两条不变量互相冲突）。说明矛盾，给出 1–2 个选项和各自代价，不要自行取舍。
