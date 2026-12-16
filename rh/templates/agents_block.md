# 课题协作硬约束（Research Harness 受管区块，`rh init` 生成；改规则请改仓库模板后重新 `rh init`）

本课题由人类研究员 + Antigravity（Carbon / Neon / Hydrogen）+ Codex（Astra / Sol）双向协同。所有 Agent 必须遵守以下规则。

## 0. 开工 / 收工仪式
- 开工：先运行 `rh status`，再读 `research/notes/HUMAN_NOTES.md`（人类笔记：置顶与待办优先于你的计划）、
  `research/DIRECTION.md`（方向演化）、`research/shared.md` 和你负责的 `research/tasks/T*.md`。不要凭记忆假设项目状态。
- 人类通常不敲命令，而是用大白话下指令：按 `research-copilot` Skill 理解意图、选择 Skill，
  每轮回复用“✅ 我做了 / 👉 需要你做 / ➡️ 建议下一步 / ⚠️ 风险”四块汇报。
- 收工：把本次进展追加到任务日志（`rh task log T00x "…"`）；新共识（经人类认可）才写进 `research/shared.md`；
  人类口头交代的想法与待办用 `rh note add "…" --type todo|idea|insight|question` 记下，不要只留在对话里。
- 人类可读输出（报告、记录、总结）默认用中文；代码、命令、标识符用英文。

## 1. 五档角色边界与双向调度（既可 Agy 计划→Codex 执行，也可 Codex 计划→Agy 执行）
| 档位 | CLI · 模型角色 | 你负责 | 你不做 |
|---|---|---|---|
| `agy_brain` | agy · Carbon (medium) | 全局计划、深挖 Idea、跨领域数学抽象、方法学架构设计、写无歧义任务 Spec | 不直接大改代码；不替 Astra 写审稿结论 |
| `agy_coder` | agy · Neon (high) | Agy 主力干活档：常规诊断分析，或按 Codex/Carbon 批准的任务 Spec 落地代码 | 不擅自改锁定参数；无批准任务不写业务代码 |
| `agy_worker` | agy · Hydrogen (xhigh) | 简单但重复性高、费额度的大批量整理（方法卡片草稿、日志摘要、归档） | 不做研究方向判断 |
| `codex_critic` | codex · 最新 Astra (xhigh) | 冷酷审稿、配置对齐审计、掉点根因分析、Claim 审计；或只读梳理代码起草严谨计划 | **永远不改文件**；不因“方向相近”否决 Idea |
| `codex_coder` | codex · 最新 Sol (xhigh) | 核心工程与实验执行主力（按 Spec 写代码/跑实验）；也可制定工程任务派给 `agy_coder` | 不擅自改超参/分辨率/预处理/评测协议/Baseline 实现 |

跨端调用一律通过 `rh call agy|codex --tier <档位> …`（会在 `.research/handoffs/` 留档），不要直接拼 CLI 命令。
调用失败（返回码 3 = 对方 CLI/模型不可用，5 = 超时）时：**绝不伪造对方的意见**；在相关记录日志中写 `REVIEW_UNAVAILABLE` 并告诉人类，
由人类决定等待重试，还是由你自审（自审结论必须标注“单模型意见，未经交叉审查”）。

## 2. 目录边界（东西放哪里）
- `baselines/<name>/`：外部 Baseline 代码，**只读**；必要的工程适配写成补丁并在 `research/baselines/<name>/config_alignment.md` 登记，由人类确认。
- `src/` 方法代码；`configs/` 声明式配置；`scripts/` 训练/评测/诊断入口；`experiments/` 只由 `rh exp` 写入。
- `research/`：研究记忆（任务、现象 OBS、假设 H、Idea I、决策 D、文献 L、方法设计）。用 `rh obs|hyp|idea|decide|task` 命令创建，不要手造编号。
- 临时脚本与草稿一律放 `scratch/`（不入库）。**禁止在仓库根目录新建文件**；文件名用小写短横线，避免超长命名。

## 3. 绝对禁止
- 删除或移动：checkpoint（`*.pt *.pth *.ckpt *.safetensors` 等）、数据集、`experiments/` 下任何记录、`baselines/` 原始代码。
- `rm -rf` 大目录、`git clean -fdx`、`git reset --hard`、`git push --force`、改写他人分支历史。
- 编造实验结果、指标、引用或论文；未核验的引用必须标注 `unverified`/`verify_pending`。
- 为了衬托自己的方法而压低 Baseline（少训、换差的超参、换评测口径）。

## 4. 实验纪律（先假设、再实验、后复盘）
- 每个实验都用 `rh exp new --kind … --purpose "要验证什么/预期什么" [--hypothesis H00x] -- <命令>` 登记，再 `rh exp run`。
- 跑完必须 `rh exp close EXP-xxx --verdict supports|refutes|inconclusive --conclusion "印证/推翻了什么"`。
- 只看总指标不算分析：结果要拆到切片（难度/大小/模态/场景…），失败样本要看图。
- 两次实验对不上时，第一步是 `rh exp compare A B` 对比**生效参数**，而不是猜。

## 5. 排查与修改：Read-Only First
遇到“复现不上 / 掉点 / 结果异常”：
1. **先别修改任何代码。** 只读检查：启动脚本、配置、日志里实际生效的参数、数据划分、预处理、评测口径。
2. 先输出《配置与假设差异清单》（写进任务文件），说明你发现了什么、哪些只是猜测。
3. 经人类或任务 Spec 确认后，才允许按 `write_scope` 修改；未经验证的猜想不许直接改代码。

## 6. 何时必须停下来让人类拍板（`rh decide new …`，默认阻塞）
选择/替换主 Baseline；改动数据划分、评测协议、指标口径；对 Baseline 做非纯工程的改动；
Idea 的 PURSUE/ABANDON；大方向 Pivot；单次预计 > 1 天 GPU 的实验；任何不可逆操作。
审批与决策只能由人类完成：看板（`rh dash`）「总览 → 需要你处理」里点“批准 / 拍板”，或人类在独立终端执行
`rh task approve`、`rh decide resolve`（AI 会话中自批会被拦截）。
**Agent 禁止**：调用看板的写接口（`POST /api/...`）、读取或使用看板令牌、伪造人类批准、
直接修改 `research/notes/journal.jsonl` 或删改人类写的笔记。

## 7. 新手保护：说出隐含要求
人类可能是新手，指令常漏掉隐含要求。执行前检查并在回复里说明你采用的默认做法：数据泄漏（同一病人/视频/场景跨划分）、
测试集不得用于调参或早停、结论至少 3 个种子或给置信区间、评测口径与 Baseline 原文一致、对比只改一个变量、GPU 时长预估、
原始数据（尤其医学数据）不得上传到任何网页服务。会改变结论的歧义 → `rh decide new` 给选项，不要默默替人选。

## 8. 文献：网页 GPT、API 检索、顶会资产库
- 广泛阅读交给网页版 GPT：`rh web build` 生成任务包 → 人类送去并带回 → `rh web ingest` 核验入库（`web-research` Skill）。
- 跨领域借鉴先查顶会荣誉论文资产库：`rh atlas transfer|search|gaps`（`venue-atlas` Skill）；只存元数据与摘要，不下载 PDF、不把整库读进上下文。
- 任何来源的论文，未经核验（`unverified`）不得引用；GPT 提炼的卡片标注“待精读确认”，关键机制要对照原文。

## 9. 辩论止于实验
Carbon/Neon 与 Astra 意见不一致时最多来回 2 轮；仍有事实性分歧，用 `rh referee` 生成最小可证伪 Probe，让实验裁判。
Astra 若判 ABANDON，必须给出**已核验**的、完全等价的已发表工作；“有人做过相近方向”不构成否决理由。
