# Playbook：探索与分析套路库

让 AI 探索时不再“想来想去就那几个”，并且越用越多。

## 三层（后者覆盖前者的同名条目）

| 层 | 位置 | 谁写 | 放什么 |
|---|---|---|---|
| 种子 | `playbook/entries/`（随插件发布） | 仓库维护者、Codex 的大规模检索 | 只放**通用**条目：去掉任何领域名仍成立 |
| 本机通用 | `$RH_PLAYBOOK_HOME/entries/`（默认 `~/.research-playbook`） | 各课题里的 AI，经 `rh playbook promote` | 跨课题积累的通用经验 |
| 本课题 | `<课题>/research/playbook/` | 本课题 AI、领域包 | 只对本课题或本领域成立的经验 |

领域专属内容（某种细胞、器官、数据集、模型家族）只能放在 `packs/<领域>/playbook/`，用 `rh pack apply` 装进课题。
`tests/test_soul.py` 和 `rh playbook lint` 会扫描每个领域包声明的专有词，阻止它们进入种子库。

## 六类条目

- **lens 体检镜头**：从哪个角度给数据、模型、评测做体检（按 `family` 分家族，探索时逐族检查覆盖）。
- **pattern motivation 模式**：好论文怎样从现象抓到痛点。
- **fix 常见简单修复**：痛点第③条必须真跑的对照。
- **tool 分析工具**：尤其是其他领域成熟的分析手段。
- **pitfall 分析陷阱**：容易得出错误结论的地方。
- **protocol 实验协议**：怎样做才可信。

## 条目格式

frontmatter：`id`（`<kind>.<短横线名>`，与文件名一致）、`title`、`kind`、`family`（仅 lens）、`tags`、`applies_to`、
`cost`、`sources`（题名、出处、年份）、`status`（seed / needs_check / verified / retired）、`scope`。
正文必须有 `## 什么时候用`、`## 最小做法`、`## 看什么信号`，建议有 `## 常见误读`、`## 相关条目`。

## 增长规则（AI 自己判断放哪一层）

1. 探索中学到新套路（尤其是外部检索得到的工具），用 `rh playbook add` 先放本课题层，状态 `needs_check`。
2. 实际用过且有效，把状态改为 `verified`，写明在哪个实验里用过。
3. 去掉领域名仍成立、能用于至少两类任务的，用 `rh playbook promote` 升到本机通用层（自动做领域词检查）。
4. 本机通用层里反复验证过的条目，可由人类或 Codex 整理后提交到种子层。
5. 不确定出处的写 `needs_check`，**绝不编造来源**。
