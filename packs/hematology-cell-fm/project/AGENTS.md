# 课题开发与云端复核

遵守[仓库规则](../../../AGENTS.md)。先读[使用说明](README.md)、[交接索引](snapshot/README.md)和[当前看板](snapshot/BOARD.md)。本仓库是独立开发环境，初始课题为空。没有活动委托时，按研究员当前要求开发。不要从旧提交、配置编号或示例脚本推断已有任务、结果、硬约束或批准。

只在研究员明确委托时交接研究工作。核对本版[课题章程](snapshot/research/charter.md)、[约束](snapshot/research/CONSTRAINTS.md)、[共识](snapshot/research/shared.md)和[笔记](snapshot/context/notes.json)。以服务器记录为准。遵守[研究副驾](../../../skills/research-copilot/SKILL.md)、[派活约定](../../../skills/research-copilot/references/dispatch.md)和[接力约定](../../../skills/research-copilot/references/relay.md)。接力回复只写指定文件，云端不替研究员审批，不运行训练或更改实验账本。

快照由服务器导出。开发时使用仓库里的 `./bin/rh` 和 `./bin/cloud`。不要在框架仓库或快照目录里初始化课题。提交前运行 `./bin/cloud size` 和 `./bin/cloud check`，保留通用检索库和代码。原始数据、病例图像、权重、临时目录和凭据不入库。
