---
name: method-design
description: Grow a method module by module from a researcher-approved pain point (or a PURSUE idea) — abstract the pain to math, borrow each module or loss only from top venues, top journals or famous AI-lab reports, test, then patch the side effect it exposes with the next borrowed piece — with a closed-loop framework diagram, loss-property analysis, a subtraction-ablation and mechanism-verification experiment plan, and an Astra review; enforced by `rh gate method`. Use after idea-gate returns PURSUE, when a method is turning into a pile of modules (A+B+C), or when planning main experiments and ablations.
---

# method-design：方法是“长”出来的，不是“拼”出来的

> 缝合怪的特征：模块平铺、每个都“有帮助”、却说不清它们之间的因果。
> 递进式生长：**最小模块解决主痛点 → 跑实验 → 诊断它暴露的新短板 → 下一个模块只针对这个短板**。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 0. 入口

- 主线：`rh gate pain PAIN-00x` 通过，即四条标准齐全且研究员裁决“立得住”（docs/DESIGN_SOUL.md ⑥）。
  旧流程 `rh gate idea I00x` 通过且 verdict=PURSUE 也可以。
- 先读 `research/CONSTRAINTS.md`：算力、数据、方法禁区都是硬边界，每个模块都要对照。
- 模板在 `references/method_templates.md`；损失函数检查在 `references/loss_properties.md`。

## 借鉴纪律：只从顶会顶刊借，每块都说得出来历

1. **先抽象**：读痛点的 `abstraction`（`rh pain show PAIN-00x`），用去掉领域词的数学语言重述：变量、目标、约束、被破坏的关系。
2. **再检索**：本地荣誉论文库 + 网页 GPT（下一节），按数学结构找，不按领域关键词找。
3. **只认白名单**：方法、模块、损失只能借自 `config/venues.json` 的 borrow 段（CVPR / ICCV / ECCV / NeurIPS / ICLR /
   ICML / AAAI / IJCAI / ACM MM / MICCAI 等主会，TPAMI / IJCV / TIP / TMI / MedIA / JMLR / TNNLS 等期刊，
   NMI / Nature BME / Nature Computational Science 等子刊），或知名 AI 机构自己发布的技术报告。
   低质量出处一律不借，领域期刊只用于证明痛点，不借方法。`rh gate method` 会逐个模块检查。
4. **生长链**：M1 借自哪篇 → 解决哪个痛点 → 实验结果 → 暴露什么新问题 → M2 借自哪篇专门补它 → …
   每个模块、每个损失都必须说得出“为什么存在”。确实没有可借的才写原创（`borrowed_from: "original: 理由"`），门禁会提醒复核。

## 从已知痛点寻找最小可借操作

设计前和每次新副作用出现时，查当前分支已有检索。痛点变化或证据不足就按 `venue-atlas/references/borrow.md` 由本地 Agent 提炼公开问题，执行 `rh atlas borrow`，默认再给网页 GPT 的顶会顶刊补漏提示。分开列出直接可用、只借局部、反证、待核。记录原方法已解决什么、类比会在哪里断、最便宜的拆除对照。已有充分证据就复用，不重复建包。网页结果不是启动工作的前置条件。没有合适机制允许空缺。

## 1. 第一个模块：最小可行机制

只实现 Idea 的核心机制，不加任何“顺手的改进”。Carbon 写 Spec，Sol 实现，Astra 只读审查 Spec：

```bash
rh handoff agy --goal "查阅 research/pains research/baselines。为 PAIN-001 的第一个借来的模块写最小实现 Spec：借自哪篇、在哪个 Baseline 上改、锁定哪些配置、预期哪个切片改善多少"
rh task new --title "M1 ScaleBypass 最小实现" --owner codex_coder --write-scope "src/,configs/method/" \
  --related PAIN-001,F003 --accept "在对齐配置上只增加 M1；以 rh exp new --kind main 登记"
rh task approve T006   # 人类
```

跑完看**目标切片**是否按预期改善（不仅是整体均值），用 `rh exp compare` 与 Baseline 对照。

## 2. 诊断 M1 暴露的新短板 → 决定是否需要 M2

用 `diagnose-failures` 的切片脚本对比 Baseline 与 M1：哪些切片仍失败？出现了什么新失败（副作用）？
只有当新短板**被证据确认**（记成新的发现 F，或 OBS / H），才去借下一个模块或损失专门补它，并在 `builds_on` 写清承接关系。
**不需要 M2 是好消息**——一个模块讲清楚一个机制，是最好的论文结构。

## 3. 写 METHOD.md（门禁按 frontmatter 检查）

`research/method/METHOD.md`：

```yaml
---
pain: PAIN-001
modules:
  - name: ScaleBypass
    addresses: [PAIN-001, F003]
    borrowed_from: {title: "Feature Pyramid Networks for Object Detection", venue: CVPR, year: 2017}
    expected_effect: "小目标切片 Dice +0.10，其余切片不下降"
  - name: BoundaryRefine
    addresses: [F007]
    borrowed_from: {title: "Boundary loss for highly unbalanced segmentation", venue: MedIA, year: 2021}
    builds_on: "ScaleBypass 找回了小目标但边界碎片化（F007，EXP-015 切片报告）"
    expected_effect: "小目标 HD95 -2mm"
framework: framework.mmd
reviews: []
---
```

- 模块 1–4 个；每个必须 `addresses` 已存在的 PAIN/F/OBS/H/EXP；第 2 个起必须 `builds_on`；每个必须有 `borrowed_from`
  （题名 + venue + 年份；大厂技术报告写 `lab` 代替 venue）。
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
5. **统计**：≥3 seed 或逐样本配对检验 / bootstrap CI。
6. **失败案例**：方法仍然失败的切片，诚实报告。

每一行都对应一个将要登记的 `rh exp`（`--kind main|ablation --hypothesis …`）。

## 7. Astra 审稿 → 门禁

```bash
rh handoff codex --goal "查阅 research/method research/ideas/I001-*.md。按审稿人视角审查方法：每个模块是否对应已证实的短板、是否有更简单的替代、消融能否证明机制、增益能否被容量/调参解释"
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
