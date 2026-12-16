---
name: probe-loop
description: Test hypotheses with the cheapest falsifiable probes and log each round as hypothesis → observation → attribution → next guess, letting experiments (not model debate) referee disagreements between Carbon and Astra. Use after diagnose-failures produced hypotheses, whenever an idea rests on an untested claim, or when two agents disagree on a fact. Updates H status (supported/refuted/inconclusive) through `rh exp new --kind probe` and `rh hyp`.
---

# probe-loop：用最便宜的实验，最快地知道自己错在哪

> 实验是唯一的裁判。一轮探针的价值不在于“成功”，而在于它让下一轮猜想更准。
> 每轮记录假设、观察与归因。收到新一轮委托后，先读 `rh task tree T编号 --overview` 比较主线空白和往轮未完项，再看最新证据。深挖要解释为何更有判断价值。实验逐项确认，同轮彼此独立，复盘后停止。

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

具体模式与密集预测例子见 `references/probe_patterns.md`。能用 0–3 级回答的，不要训练。
Oracle 上界尤其重要：**如果“完美解决 X”都只带来很小提升，就不要围绕 X 做方法**。

## 2. 写 Spec → 人类批准 → Sol 实现

在所属主线下沿用本轮任务，写清数据、划分、指标、种子和对照。按 research-copilot 的派活流程提交可独立选择的实验。下例假定 T001 是主线，T002 是新轮次，EXP-006 是同主线往轮已复盘的活动证据，已在该项 `depends_on` 中列明。

```bash
rh task dispatch --root T001 --prompt "请设计一轮验证 H003 的实验" --related H003
rh task plan T002 --evidence scratch/plan.json --summary "核对分辨率的作用" \
  --design "固定模型与样本，只改变分辨率" --guardrail "事先固定尺寸分组" --cost "按实际资源估计" \
  --write-scope "scripts/probes/,configs/probes/"
# 等待人类勾选批准。只有需要交接时才准备下列提示词。
rh handoff codex --task T002 --about H003 --goal "只实现 T002 中确认过的探针，报告验证结果"
```

## 3. 运行并复盘（必须在同一天 close）

```bash
rh exp new --task T002 --title "H003 探针：2× 分辨率推理" --kind probe --hypothesis H003 --compare-to EXP-006 \
  --purpose "支持：<32像素 组 Dice +0.1 以上；推翻：<+0.02" -- python scripts/probes/hr_infer.py
rh exp run EXP-011
rh exp compare EXP-006 EXP-011            # 确认只有预期的那一个变量不同
rh exp close EXP-011 --verdict supports --conclusion "<32像素组增加 0.13，其余组增加 0.01。仍不能区分编码器下采样与输入分辨率的影响。"
```

## 4. 更新假设，写下这一轮的四步

```bash
rh hyp set H003 --status supported --add probes=EXP-011 \
  --log "轮1小目标增加 0.13，其他增加 0.01。输入分辨率可能有限制，尚不能区分编码器下采样。"
```

收到下一轮委托，先对照主线未覆盖和未完的问题。只有继续追查这项现象更有价值时才考虑以下角度。

| 结果 | 动作 |
|---|---|
| 支持 | **深化**：把机制分解得更细，或检验它在另一个数据集/切片上是否成立 |
| 推翻 | **反转**：反面假设是什么？推翻本身常常是新的观察 → `rh obs new` |
| 不确定 | 先查噪声/配置（`rh exp compare`），再决定是否加 seed 或换更强的探针 |
| 意外发现 | 新现象比原假设更有意思时，记 OBS，与人类商量是否 Pivot |

新假设用 `rh hyp new … --motivated-by H003,EXP-011` 串起来，证据链不断。

## 追问的下一轮

每轮先回看支持与推翻条件，复盘分别传 `--observed`、`--attribution`、`--conclusion`。人类点名追问才记 `--next`。失败退出没有给科学假设反证。结果不能区分时说明是精度不足、干预无效还是两种解释本就给出同一预测。比较最简单的解释、最强替代解释和能推翻两者的反例。保留无效或相反的记录。

- 能回答的部分用 `rh why set Q001 --status answered --field "answer=依据 EXP-011，结论及边界" --log "仍不能排除什么"`。一个 H 被推翻不代表 Q 已回答。
- 用 `rh why new --parent Q001 --from EXP-011 …` 写有新证据的下一问，提出后等人选。支持时改变环境测适用边界，反驳时查看新的负例，意外成功时反查必要条件。
- 需要回头走旧分支时，读 `rh why tree` 和关联人类笔记，记录是什么新证据改变了优先级。不要把有利结果自动升级为 Idea。

## 5. 分歧交给实验裁决

Carbon 和 Astra 对**事实**有分歧时，不要让它们继续辩论：

```bash
rh referee --question "小目标失败是否主要来自标注噪声？" \
  --claim-a "Carbon：主要是下采样" --claim-b "Astra：主要是边界标注不一致" \
  --support "在高一致性标注子集上失败依旧" --refute "高一致性子集上 gap 缩小一半以上" \
  --related OBS-002,H003
```

它会生成一个裁判假设和任务。按批确认的课题须将拟议比较纳入本轮清单，等人类勾选才运行。

## 停止规则（防止无限试错）

- 同一假设连续 3 轮 `inconclusive` → `rh decide new` 让人类决定：继续、搁置（`--status parked`）还是换方向。
- 单轮探针预算超过 `project.md` 中 compute 的 10% → 先找更便宜的探针。
- 所有探针都指向“Oracle 上界很小”→ 这个痛点不值得做，回到诊断。

## 完成标准

- [ ] 所有已执行项按原判据如实复盘。支持、推翻、未定都能交付，缺测单列，不为得到支持而追加实验
- [ ] 每轮都有四步日志（`rh trail H003` 能看到完整链路）
- [ ] 被推翻的假设也保留（它们是论文“为什么不是 X”的论据）
