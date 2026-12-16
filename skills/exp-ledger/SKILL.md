---
name: exp-ledger
description: Register, run, compare and close experiments with the research-harness ledger (`rh exp`). Use for every training/eval/probe/ablation run, when a result looks wrong (compare effective configs first), when resuming after a server restart, or when asked what an old experiment concluded. Never run research experiments outside the ledger.
---

# exp-ledger：每个实验都有目的、出处和结论

> 郭必扬的教训：每次实验前想清楚“要验证什么”，结束后马上记录“印证了什么”。
> 账本把这条变成硬约束：`--purpose` 必填，跑完不 `close` 会形成“复盘债”并在看板置顶。

## 1. 登记（先写目的，再写命令）

```bash
rh exp new --title "探针：输入分辨率×2" --kind probe --hypothesis H003 --compare-to EXP-007 \
  --purpose "若下采样是主因，<5mm 病灶 Dice 应提升 >0.1；否则假设被推翻" \
  --config configs/probe_hr.yaml --param seed=0 --dataset LiTS@v1 \
  -- python scripts/train.py --cfg configs/probe_hr.yaml
```

| kind | 何时用 |
|---|---|
| `repro` | 复现 Baseline（`--baseline <name>`） |
| `diagnosis` | 导出逐样本结果、切片评测 |
| `probe` | 验证某个假设的最小实验（**必须** `--hypothesis`） |
| `main` / `ablation` | 方法主实验 / 逐模块移除消融（ablation 必须 `--hypothesis` 或在 EXPERIMENT_PLAN 中有行） |
| `legacy` / `other` | 历史导入 / 杂项 |

- `--` 之后是原样的命令（参数会被正确保留）；需要 `&&`、管道、重定向时，把整条命令写成**一个带引号的字符串**。
- `--config` 会快照配置文件并展开成参数表（之后 `compare` 用得上）；`--param k=v` 补充命令行覆盖的参数。
- 训练脚本把指标写到 `$RH_EXP_DIR/metrics.json`；改不了的官方代码用 `--metrics-file <它的结果文件>`。

```python
# metrics.json 格式（slices 可选，但诊断阶段强烈建议有）
{"overall": {"dice": 0.812, "hd95": 7.9}, "slices": {"lesion<5mm": {"dice": 0.41}}}
```

## 2. 运行

```bash
rh exp run EXP-012              # 前台
rh exp run EXP-012 --detach     # 后台（长训练）；断线/重启后 rh exp refresh 会把消失的进程标为 lost
rh exp start ... -- <cmd>       # = new + run
```

运行时注入 `RH_EXP_ID`、`RH_EXP_DIR`、`RH_PROJECT`；日志在 `experiments/EXP-012-*/run.log`；
失败会自动提取报错摘要（traceback、OOM、Killed）。

## 3. 补录结果与产物

```bash
rh exp metrics EXP-012 --file path/to/results.json --set dice=0.83 --slice "lesion<5mm:dice=0.57" \
  --figure experiments/EXP-012-x/figures/curve.png --badcase experiments/EXP-012-x/badcases/case_031.png
```

## 4. 结果不对劲时：先比配置，再猜原因

```bash
rh exp compare EXP-007 EXP-012   # 先列“生效参数”差异，再列指标差异
```

复现不上 / 掉点时按 Read-Only First：先让 Astra 只读排查
`rh call codex --tier codex_critic --purpose debug --files experiments/EXP-007-*/meta.json experiments/EXP-012-*/meta.json --prompt "列出配置与假设差异清单"`，
**不要**边猜边改代码。

## 5. 复盘（结束 48h 内必须做）

```bash
rh exp close EXP-012 --verdict supports|refutes|inconclusive|n/a \
  --conclusion "<5mm Dice +0.16，大病灶不变 → 支持 H003" --next "deepen: 换成多尺度特征而非整体放大"
```

- 结论写**观察到了什么**和**它对假设意味着什么**，而不是“效果不错”。
- 关联了假设的实验会把结论自动写进该假设的日志；然后更新假设：`rh hyp set H003 --status supported`。
- `--verdict inconclusive` 也是合法结论（说明探针设计不够尖锐，回到 `probe-loop` 重设计）。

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
