# 交给 Codex 的待办（0.3 之后的体力活）

> 先读 `docs/DESIGN_SOUL.md` 和 `docs/UI_RULES.md`。这些待办是**扩充与迁移**，不是重新设计：
> 不改漏斗、不放松人类专属操作、不把领域词写进通用层。每项都有验收标准，做完跑
> `python3 -m unittest discover -s tests -t .`。
> 工程审查与修 bug 见 `docs/CODEX_REVIEW_PROMPT.md`，建议先做审查，再做这里的扩充。

## A. 经验库扩充（最大的一块，分批做）

目标：种子库从 64 条扩到约 250 条，覆盖绝大多数 CV/ML/DL 课题。**质量优先于数量**。

1. 先列覆盖矩阵再动笔：行 = 任务类型（分类、检测、分割、生成、自监督/基础模型、检索与度量学习、视频、3D/点云、多模态/视觉语言、小样本与迁移、长尾与不平衡、噪声标签、域泛化、持续学习、模型压缩、可解释性、LLM 微调与评测），
   列 = 条目类型（lens 透镜 / pattern 套路 / fix 修复 / tool 工具 / pitfall 坑 / protocol 协议）。把矩阵写进 `scratch/playbook_matrix.md`，空格就是待补的地方。
2. 每条必须有：`什么时候用`、`最小做法`、`看什么信号` 三节；至少一个出处（题名 · venue 年份）；`status: seed`，出处没核实的写 `needs_check`。
   格式照 `playbook/README.md`，用 `rh playbook lint` 检查。
3. **透镜（lens）优先**：现有 10 个家族，每个家族补到 6–10 个，并新增家族（如“优化几何与损失曲面”“数据增强副作用”“标注协议与标注者差异”“推理时行为：TTA、温度、阈值”“特征归因与反事实”）。
   每个透镜要能落成一个**小于 1 GPU 小时**的探测实验。
4. 出处只认 `config/venues.json` 的 borrow 白名单或大厂技术报告；经典教科书/综述可作补充出处，但不能是唯一出处。
5. 用 `rh lit verify --title … --year … --venue …` 核验出处；核验通过把 `needs_check` 改为 `seed`。
6. 领域专属的经验（某种疾病、某个数据集、某个模型家族）**不进** `playbook/entries`，放进对应 `packs/<领域>/playbook/`。

验收：`rh playbook lint` 无错；`tests/test_soul.py` 通过（无领域词泄漏、≥10 个透镜家族）；矩阵中每个任务类型至少 8 条。

## B. 核实现有 `needs_check` 条目

`grep -l "needs_check" playbook/entries/*.md packs/*/playbook/*.md`，逐条用 `rh lit verify` 核实出处。核实不了就换一个可核实的出处，或保留 `needs_check` 并在正文写明原因。

## C. 把仍留在通用技能里的医学内容迁到 `packs/medical-imaging/`

通用技能里还有医学示例和字段名，插件化前要迁出去，**保持旧课题可读**：

1. `skills/idea-gate/references/medical_novelty.md` → `packs/medical-imaging/docs/`，`idea-gate` 只保留通用的“新颖性量表”，并写“领域包可能提供领域新颖性补充”。
2. `skills/diagnose-failures/references/slicing_guide.md` 中的医学切片属性（病灶体积、模态、扫描仪等）→ 领域包文档；通用版保留“按采集条件、目标大小、难度、来源切片”的说法。
3. 文献字段 `takeaway_med_data`、焦点 `med_data`：新增通用名 `takeaway_domain_data` / `domain_data`，**读取时两种都认**，写入用新名；看板和测试同步。不得批量改写已有课题的历史记录。
4. 其他技能里的医学例子（`lit-scout`、`probe-loop`、`method-design/references/loss_properties.md` 等）换成通用例子，医学版本放进领域包。

验收：`grep -rn "医学\|临床\|病灶\|med_data" skills rh --include=*.md` 只剩“临床/领域资料只取痛点”这类通用表述；旧字段的兼容测试通过。

## D. 合并真实课题（研究员会指定目录）

1. 在真实课题目录 `rh init`（只登记，不移动），`rh constraint import` 把 project.md 中的导师要求、算力、截止日导入为硬约束，再请研究员在看板上核对。
2. `rh pack apply <领域包名>`（领域包会自动带上它依赖的包），然后按该领域包里的 `CODEX_TODO.md` 做课题级任务。
3. 已有实验不要改写；新做的探索实验用 `rh exp new --kind explore --expect … --lens …` 登记。

## E. 真机核对（需要研究员在场或授权）

- 服务器上 `rh doctor`，必要时 `rh doctor --live`（会消耗模型额度，先问研究员）。
- 用 SSH 端口转发打开看板，在电脑浏览器和手机宽度下各点一遍：硬约束加/撤销、⭐/🗑/📝/↑、痛点判断、文献页 AI 拿不准的条目。
- Codex 与 Antigravity 各开一次会话，确认能看到 15 个技能，开工时读到 `research/CONSTRAINTS.md` 与 `research/HUMAN_FOCUS.md`。

## F. 插件化准备

- 插件清单（`plugin.json`、`.claude-plugin/`、`.codex-plugin/`）里的描述与关键词去掉 `medical-imaging`，改成通用描述；领域包单独说明为可选。
- 安装脚本 `tools/install.sh` 默认**不**应用任何领域包，加 `--pack <名>` 选项。
- 写一页 `packs/README.md`：领域包的格式、`leak_terms` 的作用、如何新建一个领域包。
