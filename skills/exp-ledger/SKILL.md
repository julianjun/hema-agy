---
name: exp-ledger
description: Register, run, compare and close experiments with the research-harness ledger (`rh exp`). Use for every training/eval/probe/ablation run, when a result looks wrong (compare effective configs first), when resuming after a server restart, or when asked what an old experiment concluded. Never run research experiments outside the ledger.
---

# exp-ledger：每个实验都有目的、出处和结论

> 郭必扬的教训：每次实验前想清楚“要验证什么”，结束后马上记录“印证了什么”。
> 账本把这条变成硬约束：`--purpose` 必填，跑完不 `close` 会形成“复盘债”并在看板置顶。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 1. 登记（先写清人话起因与关键防误解设定，再写命令）

研究派活先读 `rh task tree T001 --overview`，再用 `rh task tree T001` 核对本轮清单、最新审批和原话。按批确认时逐字使用人类选中的标题，传轮次的 `--task`，系统会补入原话笔记和对应分支，也可显式传 `--question`、`--tag branch:短名`。每项独立可执行，不能把其他实验塞进同一命令。已登记的失败项按原编号重试，先查批准是否仍有效。未选、待改、撤回和未批准的实验不启动。准备与计时归 `--kind other --category infra`。旧实验补关联用 `rh task map`。

看板前端是给人类看的，后端才是给 AI 复查的。登记实验时除底层 `--purpose` 外，务必提供**人话速读字段**，只把会影响人类理解结论的关键设定写进 `--guardrail`，详细超参留给 `--config` 自动归档到后端抽屉：

```bash
rh exp new --title "探针：输入分辨率×2" --kind probe --hypothesis H003 --compare-to EXP-007 \
  --task T012 --question Q001 --tag branch:scale \
  --purpose "若下采样是主因，<16像素 目标 Dice 应提升 >0.1；否则假设被推翻" \
  --why-human "检验小目标漏检是不是因为默认缩放把细微结构压没了" \
  --how-brief "固定同一套权重与划分，只把输入从 256 提到 512 对比小目标 Dice" \
  --guardrail "按主体严格隔离训练与验证，未触碰测试集" \
  --guardrail "长宽比超阈值时等比缩放补边，避免细胞形变" \
  --headline-metric dice --headline-metric hd95 \
  --config configs/probe_hr.yaml --param seed=0 --dataset LiTS@v1 \
  -- python scripts/train.py --cfg configs/probe_hr.yaml
```

| kind | 何时用 |
|---|---|
| `repro` | 复现 Baseline（`--baseline <name>`） |
| `diagnosis` | 导出逐样本结果、切片评测 |
| `probe` | 验证某个假设的最小实验（**必须** `--hypothesis`） |
| `main` / `ablation` | 方法主实验 / 逐模块移除消融（ablation 必须 `--hypothesis` 或在 EXPERIMENT_PLAN 中有行） |
| `legacy` / `other` | 历史导入 / 杂项（框架或工具工程自测必须加 `--category infra` 或 `--tag infra`，避免污染课题实验表） |

- `--` 之后是原样的命令（参数会被正确保留）；需要 `&&`、管道、重定向时，把整条命令写成**一个带引号的字符串**。
- `--config` 会快照配置文件并展开成参数表（之后 `compare` 用得上）；`--param k=v` 补充命令行覆盖的参数。
- 训练脚本把指标写到 `$RH_EXP_DIR/metrics.json`；改不了的官方代码用 `--metrics-file <它的结果文件>`。

```python
# metrics.json 格式（slices 可选，但诊断阶段强烈建议有）
{"overall": {"dice": 0.812, "hd95": 7.9}, "slices": {"object<16px": {"dice": 0.41}}}
```

## 2. 运行

```bash
rh exp run EXP-012              # 前台
rh exp run EXP-012 --detach     # 后台（长训练）；断线/重启后 rh exp refresh 会把消失的进程标为 lost
rh exp start ... -- <cmd>       # = new + run
```

运行时注入 `RH_EXP_ID`、`RH_EXP_DIR`、`RH_PROJECT`；日志在 `experiments/EXP-012-*/run.log`；
失败会自动提取报错摘要（traceback、OOM、Killed）。

## 3. 补录结果、图表与核心指标（让人类打开看板就能看图看表）

```bash
rh exp metrics EXP-012 --file path/to/results.json --set dice=0.83 --slice "object<16px:dice=0.57" \
  --headline-metric dice \
  --figure experiments/EXP-012-x/figures/curve.png \
  --badcase experiments/EXP-012-x/badcases/case_031.png \
  --table experiments/EXP-012-x/results_by_center.csv
```

## 4. 结果不对劲时：先比配置，再猜原因

```bash
rh exp compare EXP-007 EXP-012   # 先列“生效参数”差异，再列指标差异
```

复现不上 / 掉点时按 Read-Only First：先让 Astra 只读排查
`rh handoff codex --about EXP-007,EXP-012 --goal "列出配置与假设差异清单"`，
**不要**边猜边改代码。

## 5. 复盘与人话结论笔记（结束后立即回答最初的问题）

把观察、归因和结论分开，未被问到时不填 --next，并用 `--takeaway` 写一段**直接回答最初疑问的大白话结论笔记**（看板实验卡片会置顶展示，人类也可在下方直接补充批注）。已有实验也可用 `rh exp digest` 随时补齐人话解读：

```bash
rh exp close EXP-012 --verdict inconclusive --observed "实测与对照的区间重叠，见切片表" \
  --attribution "小组样本不足，尚不能排除来源构成差异" --conclusion "当前不能区分两个解释" \
  --takeaway "放大分辨率后总体指标有轻微上升，但小样本区间重叠，暂时还不能断定缩放是唯一主因。"
```

```bash
rh exp digest EXP-012 --why-human "检验输入缩放是否压丢了小目标细节" \
  --how-brief "固定训练划分，对比 256 与 512 输入在小目标切片上的表现" \
  --guardrail "仅在验证集切片统计，未动用独立外测集" \
  --takeaway "小目标 Dice 提升 +0.16、大目标不变，明确支持下采样丢失细节的判断。"
```

- 结论写**观察到了什么**和**它对假设意味着什么**，而不是“效果不错”。
- **接力轮次（方案由执笔方写、收获由执笔方做）只记事实**：数据与划分、生效配置、种子、代码版本、数值和区间，以及和方案里跑前判据逐条对照的结果。`--verdict` 只按预先写好的判据判定，判据没覆盖就用 `n/a` 或 `inconclusive`，`--attribution` 不填，`--takeaway` 写一句带数字和对照的事实。不推断原因、不写“说明了什么”、不提下一步，解读交给执笔方的收获与小结（见 research-copilot 接力约定的“跑完入库”）。全部结束后推送仓库并生成收获提示词。
- 引用文献数值作对照时写明“文献报告，未经本地复现”，不把它当成我们的实测结果，也不和本地数字直接相减。
- 关联了假设的实验会把结论自动写进该假设的日志；然后更新假设：`rh hyp set H003 --status supported`。
- `--verdict inconclusive` 也是合法结论（说明探针设计不够尖锐，回到 `probe-loop` 重设计）。

### 看板展示约定

- 一次研究只突出一项核心比较。标题说明研究问题，摘要第一句给对照数值、单位和边界，简短说明怎样比较及防误解条件。AI 自发实验同样要求。人类未问时不写后续建议，严禁从后台补回人类清空的内容。
- 有对照表时用已核验的真实汇总数据生成 JSON，再运行 `rh exp digest EXP-xxx --display scratch/…/panel.json`。下列空值是格式示例。缺证据不填数。小数统一单位，百分比填 0 到 100 的值。比较变化用百分点。每库、每个条件各一列，最多 8 列 12 行。第一列为默认视图。
- `priority` 为 main（本轮主结果）、normal（普通）、support（辅助核查）。计时与准备仍标 infra。可选 `report` 只指向 research 下的无主体标识、无原图、无外部资源、自包含 HTML。运行后通过看板只读视图核对图表与来源，绝不读取令牌或写接口。

```json
{"priority":"main","title":"对比的研究问题","label":"宏 F1","unit":"%","columns":["外测一","外测二"],"rows":[["模型甲",null,null],["模型乙",null,null]],"caption":"注明数据来源、对照方式、反例或局限"}
```

一轮交付前重读 `rh task tree T001`。逐项区分有判别力的结果、未定、缺测和条件未触发，保留反向结果与边界。用原话回答这一轮能解决哪一部分。一次成功运行、一个子结论和整项委托分开记录。

只看活动实验。研究员点名才可用 `rh exp archive --keep-protected EXP-xxx` 或 `rh exp restore EXP-xxx`。不扫描磁盘实验目录、旧交付、临时结果或回收目录。保留的资源不构成活动证据。永久删除只由研究员在看板确认。

## 6. 查询与续接

```bash
rh exp list [--status running|failed|lost] [--kind probe]
rh exp show EXP-012
rh exp refresh                 # 刷新所有 running 状态（服务器重启后先做这个）
rh exp import outputs/old_run --title "去年的 baseline"   # 把账本外的历史运行补登记
rh gate ledger                 # 复盘债、丢失运行、无假设的 probe/ablation
```

## 纪律（Sol 必须遵守）

- 不在账本外跑研究实验；调试性小运行放 `scratch/`，不进入论文结论。
- 不删除 `experiments/` 下任何东西；失败的实验同样是证据。
- 不擅自改 Spec 锁定的参数；需要改 → 停下来写进任务日志，请 Carbon/人类确认。
- 单次预计 > 1 天 GPU 的实验先 `rh decide new` 请人类批准。
- Baseline 要用与我们方法**同等**的调参预算，绝不压低。

## 完成标准

- [ ] 每个结束的实验都 `close` 了（`rh gate ledger` 无复盘债）
- [ ] probe/ablation 都关联了假设
- [ ] 关键对比都能用 `rh exp compare` 说清参数差异
