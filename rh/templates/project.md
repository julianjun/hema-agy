---
title: "{title}"
stage_mode: exploring             # exploring：方向还模糊、先广泛读和复现 → focused：已收敛到 1–2 个研究问题
# ── 人的约束（Agent 每次做计划前都要读；写大白话即可）──────────────────
interests: []                     # 你自己感兴趣/擅长的：例 [小目标分割, 不确定性, 自监督]
advisor_requirements: ""          # 导师要求：例 "老师希望做 CT 肝脏相关，最好能用组里的私有数据"
graduation_requirements: ""       # 毕业要求：例 "需要 1 篇 CCF-A 或 MICCAI 主会，明年 6 月前投出"
compute: ""                       # 算力：例 "2×RTX 4090 24G，单次实验 ≤ 12h"
deadline: ""                      # 例 "2027-03 MICCAI 截稿"
data_access: ""                   # 手里有什么数据：公开 / 私有 / 需要申请
rough_idea: ""                    # 模糊的想法或怀疑的痛点（可以很粗糙，甚至只是一句话）
current_direction: ""             # 当前方向（由 `rh direction set` 自动维护，历史见 research/DIRECTION.md）
# ── 课题定义（探索期可以空着，收敛后补全）──────────────────────────────
domain: ""                        # 例：medical-imaging / general-cv / ml / nlp
task: ""                          # 例：CT 低剂量去噪 / 小病灶分割（方向定了再写）
target_venues: [CVPR, ICCV, ECCV, NeurIPS, ICLR, ICML, AAAI, IJCAI, ACM-MM, MICCAI]
floor_venue: MICCAI               # 底线（低于此档的不作为投稿目标）
contribution_type: undecided      # undecided / method / dataset / benchmark / analysis —— 收敛时尽早定（AURORA 教训）
research_questions: []            # 收敛后最多 2 条，可证伪、可被实验回答；其余问题应是子问题/消融
datasets: []                      # 例：[{name: LIDC-IDRI, version: v1, split: official}]
metrics: []                       # 主指标 + 领域相关指标
constraints: []                   # 领域约束（如医学：窗宽窗位、细微结构过平滑、临床可用性）
language: zh-CN
status: chartering                # chartering → baselining → diagnosing → probing → designing → experimenting → writing
---

## 一段话说明课题（给一个外行审稿人看；探索期可以写“我想弄清楚……”）

## 为什么现在值得做（真实痛点从哪里来）

## 不做什么（边界）

## 成功标准（什么结果出来算“这篇论文成立”）
