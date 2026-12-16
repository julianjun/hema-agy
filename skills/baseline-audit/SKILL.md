---
name: baseline-audit
description: Reproduce a chosen baseline faithfully and prove it with a config alignment table (paper claim vs official code default vs what actually ran) before any diagnosis or comparison. Use after baseline-scout, whenever a reproduction misses the paper number, when results drift between runs, or before trusting any baseline number. Read-only audit first; writes research/baselines/<name>/config_alignment.md and passes `rh gate baseline <name>`.
---

# baseline-audit：先证明“我们跑的就是它”，再谈它哪里不行

> 配置漂移会制造**假痛点**：分辨率、归一化、评测口径差一点，你“诊断”出的失败模式就只是你自己的 bug。
> 因此本 Skill 的产物不是一个数字，而是一张**三列对齐表**：论文声明 / 官方代码默认 / 我们实际生效。

需要另一位助手时，默认把 `rh handoff` 的完整输出交给人类转发。人可互换分工。未收到回复标记待回传。

## 0. 前置

- 主 Baseline 已由人类决策选定（`baseline-scout`）；代码在 `baselines/<name>/`，**只读**。
- 准备一个任务：`rh task new --title "复现 <name>" --owner codex_coder --write-scope "scripts/,configs/,baselines/<name>.patches/"`。

## 1. 只读审计（Astra，先不改任何代码）

```bash
rh handoff codex --goal "查阅 baselines/<name> research/project.md。读论文实现细节与官方代码，按 references/alignment_checklist.md 逐项填写：论文声明 / 官方代码默认 / 我们计划生效；标出论文与代码不一致之处"
```

把结果整理成 `research/baselines/<name>/config_alignment.md`（模板见 `references/config_alignment_template.md`）。
表格的“一致性”列只能填：`一致` / `必要适配` / `不一致` / `未知`。

## 2. 复现运行（Sol，按任务 Spec）

```bash
rh exp new --title "<name> 复现 seed0" --kind repro --baseline <name> \
  --purpose "按对齐表复现 <name>，目标 <metric> 与论文差距 ≤ 容差" \
  --config configs/<name>_repro.yaml --metrics-file baselines/<name>/<官方结果文件> -- <官方训练+评测命令>
rh exp run EXP-00x --detach
```

- **必须从启动日志里确认实际生效的参数**（打印出的配置、数据集长度、输入尺寸），回填对齐表的第三列。
- 建议至少 2 个 seed；只跑一次无法区分“复现差距”和“随机波动”。
- 不得为“跑通”而悄悄改动：任何对 Baseline 的代码改动都写成 `baselines/<name>.patches/*.patch`，
  在对齐表中登记为“必要适配”，说明原因（如显存不足调整 batch size + 线性缩放学习率）。

## 3. 复现不上时（Read-Only First）

1. `rh exp compare` 对比两次运行的生效参数；
2. 让 Astra 只读排查并输出《配置与假设差异清单》（写进任务文件），每一条标注“已证实 / 猜测”；
3. 人类确认后才改；每改一项就是一个新的 repro 实验（便于定位是哪一项起作用）。

常见根因（按经验频率）：评测口径（按样本平均 vs 全部像素、是否包含空标签样本、HD95 实现）、
预处理（重采样间距、强度截断窗、归一化统计量）、数据划分、训练轮数/学习率调度被缩短、
后处理（最大连通域、TTA、集成）未开启、预训练权重不同。完整清单见 `references/alignment_checklist.md`。

## 4. 判定与门禁

在 `config_alignment.md` 的 frontmatter 写：

```yaml
verdict: REPRODUCED      # REPRODUCED | PARTIAL | FAILED | PENDING
paper_metric: 0.823
our_metric: 0.818
tolerance: 0.01          # 事先定好（如 1 个百分点或论文报告的标准差），不能事后放宽
repro_exps: [EXP-003, EXP-004]
adaptations_ack: D002    # 有“必要适配”时：人类确认这些适配的决策
accepted_by: D003        # 仅 PARTIAL：人类接受“部分复现也可作为对比基准”的决策
```

```bash
rh gate baseline <name>
```

门禁要求：对齐表 ≥6 项、无“未知”和“不一致”、必要适配有人类决策、复现实验已成功登记、
REPRODUCED 的差距在容差内、PARTIAL 需人类接受。FAILED/PENDING 的 Baseline **不得**用于诊断或对比。

## 5. 复现记录 `research/baselines/<name>/repro.md`

记录：使用的提交号、环境、seed、每次运行的结果与差距、踩过的坑（下一个课题能直接复用）。

## 人类决策点

- 必要适配是否可接受（`adaptations_ack`）；
- 差距超出容差时：继续排查、接受 PARTIAL、还是更换 Baseline；
- 论文数字依赖额外技巧（集成/TTA/额外数据）时，我们的对比口径怎么定（必须在论文中写明）。

## 完成标准

- [ ] `rh gate baseline <name>` PASS（每个主 Baseline）
- [ ] 对齐表第三列来自**实际运行日志**，不是从配置文件推断
- [ ] `repro.md` 记录了提交号、seed、结果与坑
