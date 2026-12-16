# 维护 Research Harness 和课题

先看当前请求、`git status -sb` 与最近的提交。面向研究员的说明默认用中文。

**保留 Gemini 和 Claude 共用的开发环境。** 每个分支在提交前运行 `./bin/cloud size`。Gemini 单仓库上限为 5,000 个文件、100 MB（100,000,000 字节），按整个分支的文件计算。4,000 个文件或 80 MB 起检查增长来源。先去掉重复生成物，复用图表和文献字段，保留代码、测试、研究员原话、主线、方案、证据和离线检索。避免提交缓存、临时目录和反复改写的大型二进制文件。不要改写历史。详见 [接力说明](docs/RELAY.md)。

**用户提到课题、实验编号、研究计划、论文或结果复核时，先到[课题入口](packs/hematology-cell-fm/project/AGENTS.md)**，运行 `./bin/cloud status`。真实课题源码、研究员原话、证据和离线文献都在检出中。先按主线定位，按需查原记录。本地账本掌握执行与批准状态，云端提交的计划和复核意见保存在该目录下的 `review/`。

维护框架时先读 [设计原则](docs/DESIGN_SOUL.md)、[看板规则](docs/UI_RULES.md) 和相关技能。用户课题各自安装，普通安装不带出随仓库保存的课题快照。

## 新环境上手

在仓库根目录用 Linux、Python 3.9+、Bash 和 Git 即可。直接运行当前检出的 `./bin/rh`，避免误用 PATH 中另一份安装。无需安装 Python 包、登录模型、配置密钥或连接 GPU。

| 目的 | 命令 |
| --- | --- |
| 验证 CLI、经验库、主线与看板 | `python3 tools/dev.py smoke` |
| 在桌面浏览器预览合成课题 | `python3 tools/dev.py demo --port 8765` |
| 只测任务、证据和实验整理 | `python3 -m unittest tests.test_outline tests.test_planning tests.test_collection` |
| 完整离线检查，与 GitHub Actions 一致 | `python3 tools/dev.py check` |

`tools/dev.py` 为子进程提供临时 HOME 和示例课题，不继承真实课题路径、模型配置或密钥。示例从一个问题创建主线，记录两个角度和待设计的首轮，并为首轮生成一份网页顾问提示词。看板只读，退出清理。需要回环端口和能执行脚本的临时目录。测试有预期的拒绝消息，检查最终汇总和退出码。

## 从哪里读代码

| 改动 | 实现与验证入口 |
| --- | --- |
| 命令、课题初始化、技能安装 | `bin/rh` → `rh/cli.py`，`rh/workspace.py`、`rh/templates/`、`tools/install.sh`、`rh/skillcopy.py`，测试见 `test_core.py`、`test_doctor_install.py` |
| 聊天和看板派活、证据与审批 | [派活约定](skills/research-copilot/references/dispatch.md)，`rh/records.py`、`planning.py`、`outline.py`、`datachecks.py`，测试见 `test_outline.py`、`test_planning.py` |
| 实验、发现、可见性与阶段 | `rh/ledger.py`、`collection.py`、`findings.py`、`status.py`、`gates.py`，测试见 `test_collection.py`、`test_funnel.py`、`test_soul.py` |
| 方案卡、接力（执笔方出方案和小结，本地助手审稿、执行、核对）、研究脉络与看图 | `rh/readable.py`、`consult.py`、`relay.py`、`handoff.py`（给执笔方的每条消息必带的规矩）、`story.py`、`looks.py`，约定见 `skills/research-copilot/references/relay.md` 与 `dispatch.md`，人用说明 `docs/RELAY.md`，测试见 `test_consult.py`、`test_relay.py`、`test_handoff.py` |
| 公开仓库和 Gemini 导入容量 | `rh/hub.py`、`rh/boardmd.py`、`rh/capacity.py`，课题包导出见 `packs/*/project/portable/`，测试见 `test_relay.py`、`test_pack_export.py` |
| 桌面看板 | `rh/dashboard/server.py` 与 `rh/dashboard/static/`，测试见 `test_dashboard.py`。前端改动另用浏览器检查相关交互 |
| 文献、资料和经验 | `rh/lit/`、`rh/webresearch.py`、`rh/atlas/`、`rh/playbook.py`，通用种子在 `playbook/`，领域专有内容放在 `packs/` |
| 跨端协作 | `rh/bridges/`、`config/models.yaml`、`rh/prompts/roles/`，离线测试使用 `tests/mocks/` |

## 保留的行为

- 研究员从原问题出发，先定主线，再逐轮选择独立实验。开启分批确认后，只允许当前版本中逐项获批的实验。保留旧课题读取能力。核对 `task tree --overview`、完整任务树、看板和登记入口对同一记录的解释。
- 审批、拍板、标红和删除归人。遵守用户的删改与清空，只展示活动证据。不得用已收起的原文件或旧摘要补回结果。实验成功退出不代表科学结论成立。
- 框架测试使用临时课题和模拟服务。不要在源码根或快照目录运行 `rh init`，不要把技能装到这里。只有研究员授权同步的课题按其导出约定保留活动记录。不得提交账号凭据、私有运行目录、原始数据、医学图像、权重或回收内容。
- 课题规则由 `rh/templates/agents_block.md` 生成。框架开发说明放在本文件。改动行为时同步相关技能、使用说明与测试。回归样例可参考 `tests/_util.py` 的 `ProjectCase`。

[架构](docs/ARCHITECTURE.md) 说明整体取舍。[0.3 验收记录](docs/REVIEW_NOTES.md) 及同期审查提示词和待办用于了解历史。以当前委托、源码和测试核对现状，勿自动重做历史任务。交付时说明改动、验证结果、未验证范围，以及既有课题是否需要刷新技能、规则或重启看板。
