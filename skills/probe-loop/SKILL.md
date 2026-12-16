---
name: probe-loop
description: Test hypotheses with the cheapest falsifiable probes and log each round as hypothesis → observation → attribution → next guess, letting experiments (not model debate) referee disagreements between Carbon and Astra. Use after diagnose-failures produced hypotheses, whenever an idea rests on an untested claim, or when two agents disagree on a fact. Updates H status (supported/refuted/inconclusive) through `rh exp --kind probe` and `rh hyp`.
---

# probe-loop：用最便宜的实验，最快地知道自己错在哪

> 实验是唯一的裁判。一轮探针的价值不在于“成功”，而在于它让下一轮猜想更准。
> 每轮固定四步：**假设 → 观察 → 归因 → 下一轮猜想**，并且全部落在账本里。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 0. 开始前

- 选一个 `open` 的假设：`rh hyp list --status open`；`rh trail H003` 看它从哪个 OBS 来。
- 判据必须**先写死**（`criteria_support` / `criteria_refute`）。没有就先补：
  `rh hyp set H003 --field criteria_support="…" --field criteria_refute="…"`
- 先写出预算与退出条件、负对照、实用等效范围、独立样本单位和误差方向。用重复种子或区间估计噪声。区间过宽就报不确定，阴性结果不自动证明相反机制。

## 1. 选最便宜的探针（成本从低到高）

| 级别 | 探针 | 何时用 | 典型成本 |
|---|---|---|---|
| 0 | **统计量**：直接在数据/现有预测上算 | 假设涉及数据性质（噪声、分布、尺度） | 分钟 |
| 1 | **Oracle 上界**：推理时给模型“作弊”信息 | 判断“如果解决了 X，能提升多少” | 分钟–小时 |
| 2 | **手工规则 / 非学习方法** | 判断问题是否需要学习才能解决 | 小时 |
| 3 | **推理时替换 / 消融**（输入打乱、遮挡、换组件） | 判断模型依赖什么 | 小时 |
| 4 | **合成数据控制变量** | 需要精确控制单个因素 | 小时–天 |
| 5 | **小规模训练**（子集、少轮数、单一改动） | 前面都无法回答时 | 天 |

具体模式与医学影像例子见 `references/probe_patterns.md`。能用 0–3 级回答的，不要训练。
Oracle 上界尤其重要：**如果“完美解决 X”都只带来很小提升，就不要围绕 X 做方法**。

## 2. 写 Spec → 人类批准 → Sol 实现

Carbon 起草 Spec（锁定数据、划分、指标、seed、对照实验），Astra 只读检查判据是否真的能区分候选解释：

```bash
rh handoff agy --goal "查阅 research/hypotheses/H003-*.md。为 H003 设计最便宜的探针：写出对照组、唯一改动、指标、判据、预计成本；给出两种结果各意味着什么"
rh task new --title "H003 探针：病灶区 2× 分辨率推理" --owner codex_coder \
  --write-scope "scripts/probes/,configs/probes/" --related H003 \
  --accept "以 rh exp --kind probe --hypothesis H003 --compare-to EXP-006 登记并运行"
rh task approve T004            # 人类在终端执行
rh handoff codex --task T004 --about H003 --goal "依据已批准的 T004 实现最小探针，报告验证结果"
```

## 3. 运行并复盘（必须在同一天 close）

```bash
rh exp new --title "H003 探针：2× 分辨率推理" --kind probe --hypothesis H003 --compare-to EXP-006 \
  --purpose "支持：<2ml 组 Dice +0.1 以上；推翻：<+0.02" -- python scripts/probes/hr_infer.py
rh exp run EXP-011
rh exp compare EXP-006 EXP-011            # 确认只有预期的那一个变量不同
rh exp close EXP-011 --verdict supports --conclusion "<2ml 组 +0.13，其余组 +0.01：分辨率是主因之一" \
  --next "深化：区分是编码器下采样还是输入分辨率"
```

## 4. 更新假设，写下这一轮的四步

```bash
rh hyp set H003 --status supported --add probes=EXP-011 \
  --log "轮1｜假设：下采样丢失小病灶｜观察：<2ml +0.13，其他 +0.01｜归因：输入分辨率限制成立；尚不能区分编码器下采样｜下一轮：保持输入分辨率，只减少一次下采样"
```

下一轮四选一：

| 结果 | 动作 |
|---|---|
| 支持 | **深化**：把机制分解得更细，或检验它在另一个数据集/切片上是否成立 |
| 推翻 | **反转**：反面假设是什么？推翻本身常常是新的观察 → `rh obs new` |
| 不确定 | 先查噪声/配置（`rh exp compare`），再决定是否加 seed 或换更强的探针 |
| 意外发现 | 新现象比原假设更有意思时，记 OBS，与人类商量是否 Pivot |

新假设用 `rh hyp new … --motivated-by H003,EXP-011` 串起来，证据链不断。

## 追问的下一轮

每轮先回看支持与推翻条件，复盘分别传 `--observed`、`--attribution`、`--conclusion`、`--next`。失败退出没有给科学假设反证。结果不能区分时说明是精度不足、干预无效还是两种解释本就给出同一预测。比较最简单的解释、最强替代解释和能推翻两者的反例。保留无效或相反的记录。

- 能回答的部分用 `rh why set Q001 --status answered --field "answer=依据 EXP-011，结论及边界" --log "仍不能排除什么"`。一个 H 被推翻不代表 Q 已回答。
- 用 `rh why new --parent Q001 --from EXP-011 …` 写有新证据的下一问，提出后等人选。支持时改变环境测适用边界，反驳时查看新的负例，意外成功时反查必要条件。
- 需要回头走旧分支时，读 `rh why tree` 和关联人类笔记，记录是什么新证据改变了优先级。不要把有利结果自动升级为 Idea。

## 5. 分歧交给实验裁决

Carbon 和 Astra 对**事实**有分歧时，不要让它们继续辩论：

```bash
rh referee --question "小病灶失败是否主要来自标注噪声？" \
  --claim-a "Carbon：主要是下采样" --claim-b "Astra：主要是边界标注不一致" \
  --support "在高一致性标注子集上失败依旧" --refute "高一致性子集上 gap 缩小一半以上" \
  --related OBS-002,H003
```

它会生成一个裁判假设和一个待批准的任务；按本 Skill 流程跑完即可。

## 停止规则（防止无限试错）

- 同一假设连续 3 轮 `inconclusive` → `rh decide new` 让人类决定：继续、搁置（`--status parked`）还是换方向。
- 单轮探针预算超过 `project.md` 中 compute 的 10% → 先找更便宜的探针。
- 所有探针都指向“Oracle 上界很小”→ 这个痛点不值得做，回到诊断。

## 完成标准

- [ ] 至少一个假设 `supported`，且有 ≥1 个已 close 的 probe 实验支撑
- [ ] 每轮都有四步日志（`rh trail H003` 能看到完整链路）
- [ ] 被推翻的假设也保留（它们是论文“为什么不是 X”的论据）
