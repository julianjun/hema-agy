---
name: method-design
description: Grow a method module by module from a PURSUE idea — each module tied to a diagnosed weakness and built on what the previous one exposed — with a closed-loop framework diagram, loss-property analysis, a subtraction-ablation and mechanism-verification experiment plan, and an Astra review; enforced by `rh gate method`. Use after idea-gate returns PURSUE, when a method is turning into a pile of modules (A+B+C), or when planning main experiments and ablations.
---

# method-design：方法是“长”出来的，不是“拼”出来的

> 缝合怪的特征：模块平铺、每个都“有帮助”、却说不清它们之间的因果。
> 递进式生长：**最小模块解决主痛点 → 跑实验 → 诊断它暴露的新短板 → 下一个模块只针对这个短板**。

## 0. 入口

- `rh gate idea I00x` 通过且 verdict=PURSUE（人类拍板）。
- 模板在 `references/method_templates.md`；损失函数检查在 `references/loss_properties.md`。

## 1. 第一个模块：最小可行机制

只实现 Idea 的核心机制，不加任何“顺手的改进”。Carbon 写 Spec，Sol 实现，Astra 只读审查 Spec：

```bash
rh call agy --tier agy_brain --purpose plan --files research/ideas/I001-*.md research/baselines \
  --prompt "为 I001 的核心机制写最小实现 Spec：在哪个 Baseline 上改、改哪里、锁定哪些配置、预期哪个切片改善多少"
rh task new --title "M1 ScaleBypass 最小实现" --owner codex_coder --write-scope "src/,configs/method/" \
  --related I001,OBS-002 --accept "在 nnunet 对齐配置上只增加 M1；以 rh exp --kind main 登记"
rh task approve T006   # 人类
```

跑完看**目标切片**是否按预期改善（不仅是整体均值），用 `rh exp compare` 与 Baseline 对照。

## 2. 诊断 M1 暴露的新短板 → 决定是否需要 M2

用 `diagnose-failures` 的切片脚本对比 Baseline 与 M1：哪些切片仍失败？出现了什么新失败？
只有当新短板**被证据确认**（新的 OBS 或 H），才加下一个模块，并在 `builds_on` 写清承接关系。
**不需要 M2 是好消息**——一个模块讲清楚一个机制，是最好的论文结构。

## 3. 写 METHOD.md（门禁按 frontmatter 检查）

`research/method/METHOD.md`：

```yaml
---
idea: I001
modules:
  - name: ScaleBypass
    addresses: [OBS-002, H003]
    expected_effect: "<2ml 病灶 Dice +0.10，其余切片不下降"
  - name: BoundaryRefine
    addresses: [OBS-005]
    builds_on: "ScaleBypass 找回了小病灶但边界碎片化（OBS-005，EXP-015 切片报告）"
    expected_effect: "小病灶 HD95 -2mm"
framework: framework.mmd
reviews: []
---
```

- 模块 1–4 个；每个必须 `addresses` 已存在的 OBS/H/EXP；第 2 个起必须 `builds_on`。
- 正文写：动机（引用证据）、机制、为什么直接套用现有方法不行、损失函数性质、复杂度/显存开销。

## 4. 逻辑闭环图 `research/method/framework.mmd`

图必须走完 **痛点 → 被打破的前提 → 模块 → 可观测的预期现象 → 验证实验**，每个模块名都要出现在图里。
画不进去的模块，说明它和主线没有因果关系——删掉它，或者回到诊断。示例见 `references/method_templates.md`。

## 5. 损失函数（如有新损失或改动）

按 `references/loss_properties.md` 逐条写出：值域、梯度在极端情况的行为、空目标行为、与评测指标的关系、
与已有损失的量级和权重。能给出一个简单的性质证明或推导更好（例如它是某指标的上界/光滑近似）。

## 6. 实验计划 `research/method/EXPERIMENT_PLAN.md`

必须包含（模板见 references）：
1. **主对比**：所有已对齐的 Baseline，同协议、≥2 个数据集（最好跨中心/厂商），报告参数量/显存/训练时长。
2. **减法消融**：完整方法逐一去掉每个模块（行名写 `w/o <模块名>`，门禁会检查）。
3. **机制验证**：证明增益来自所说的机制——目标切片的 gap 是否缩小、Oracle 上界的多少被拿回、
   特征/可视化是否支持机制解释。
4. **公平性对照**：同等参数量/训练时长的加宽 Baseline，排除“只是更大”。
5. **统计**：≥3 seed 或逐病例配对检验 / bootstrap CI。
6. **失败案例**：方法仍然失败的切片，诚实报告。

每一行都对应一个将要登记的 `rh exp`（`--kind main|ablation --hypothesis …`）。

## 7. Astra 审稿 → 门禁

```bash
rh call codex --tier codex_critic --purpose review --files research/method research/ideas/I001-*.md \
  --prompt "按审稿人视角审查方法：每个模块是否对应已证实的短板、是否有更简单的替代、消融能否证明机制、增益能否被容量/调参解释"
```

把 handoff id 写进 `reviews`，处理 fatal/major 意见后：

```bash
rh gate method
```

## 人类决策点

- 是否需要 M2（还是一个模块就够）；
- 主对比的数据集与 Baseline 列表（决定论文的说服力和算力预算）；
- Astra 的 major 意见是否接受。

## 完成标准

- [ ] `rh gate method` PASS（无 WARN 更好）
- [ ] 每个模块都有对应实验证明“目标切片按预期改善”
- [ ] EXPERIMENT_PLAN 每一行都能映射到 `rh exp` 登记
