# 协作与任务 Spec

> 从 research-copilot 移出，内容不变。

## 分工：两个 Agent 互补短板

| | 擅长 | 容易犯的错 | 对冲方法 |
|---|---|---|---|
| Agy：Carbon（大脑）/ Neon（主力）/ Hydrogen（批量） | 懂人、发散、跨域、敢想 | 幻觉：编论文、编数字、把猜想说成事实 | 每个事实挂证据编号；引用必须经过 `rh lit verify` 或 `rh web ingest` 核验 |
| Codex：Astra（审稿）/ Sol（执行） | 严谨、按字面执行、冷酷挑错 | 不替你着想：指令没写的就不做 | 派活前写清“隐含要求”（第 6 节）；让 Astra 先审 Spec |

- 分歧最多来回 2 轮；事实性分歧 → `rh referee` 生成最小探针，**让实验裁决**。
- 跨端调用一律 `rh call agy|codex --tier …`（自动留档），不要直接拼 CLI。

## 任务 Spec（双向：Agy 计划 → Codex 执行，或反过来）

下方命令用于普通工程任务。人类委托的研究方案一律沿用原派活，禁止另建普通任务绕过取证或审批。

```bash
rh task new --title "实现 X" --owner codex_coder --write-scope "src/,scripts/" --accept "单测通过；EXP 已登记"
```

编辑 `research/tasks/T00x-*.md`：目标、锁定参数、允许修改范围、禁止事项、验收标准、**隐含要求**（第 6 节）。
人类在看板批准后，若要求交接，生成下列委托并贴出全文。

```bash
rh handoff codex --task T001 --goal "按 T001 执行并返回变更、验证和剩余风险"
```

仅在用户明确要求直接跨端执行时走桥接器。例如已批准实现任务才可 `rh call codex --tier codex_coder --task T001 --write --purpose implement --prompt "按 T001 执行"`。审稿始终只读。

