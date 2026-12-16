# 从一个痛点找到可借的操作

当研究员说“针对当前痛点找可借鉴的论文”“帮我设计 Methods”“上一步有效但又带来问题”“让网页 GPT 也找找”，由本地 Agent 完成以下工作。只问建议时仍遵守只读模式。新课题无具体问题的首次摸底沿用 survey。

## 1. 先形成一个可被推翻的问题

读最新人类笔记、方向、`rh why tree`、相关 OBS/H/I、METHOD.md 和父实验结论及失败切片。有多个分支时以人指的分支为准。先写给人看一句话，包含“在哪个切片、相对什么对照、什么变化、还要保住什么”。标出本地证据编号。查相反样本。区分实测、推断、待查。无观察时用假设场景，允许“现象不存在”。有两个问题就分两次查。

若是上一模块的新副作用，先记录原收益、引入的改动、新损害、一个不加模块的替代解释。比如降噪后边界变钝，既查局部正则化，也查插值与取样。若调回一个参数就能消掉问题且保住原收益，应优先提这个对照。不要用检索命中来证明根因。

在本地建 `scratch/borrow/<简短名>.json`。下面仅演示格式，按实际证据全部重写。人不需要填写。不要原样导出本地记录、未公开结果、标识、路径、密钥或患者资料。每句话均需适合公开。规则检查只拦部分常见敏感格式。

```json
{
  "pain": "若去噪后细线变钝，怎样判断哪一步损害了突变信息？",
  "status": "hypothesis",
  "preserve": "保留平坦区域的降噪收益和细线连续性。",
  "constraints": "无配对干净图像。优先低算力，可在两张 RTX 3090 以内一天内验证。未知时间明确写未知。",
  "structure": "同一高频带混有独立噪声与连贯突变。希望只抑制前者。",
  "alternatives": "重采样本身丢细节，或平滑不区分局部结构。两者对固定采样后的边缘误差有不同预测。",
  "gap": "补充三维表面重建、信号处理的反例和无需配对监督的操作。",
  "queries": {
    "near": "image denoising preserves thin boundaries",
    "far": "surface reconstruction smooth textureless regions preserve sharp geometry",
    "operation": "spatially adaptive regularization discontinuity piecewise smooth estimation",
    "counter": "edge preserving denoising failure ringing oversmoothing"
  }
}
```

`status` 用 `hypothesis`、`observed` 或 `side_effect`。英文四问必须不同。near 还原设定，far 替换对象和领域并保留因果或数学关系，operation 用统计或算法语言表达，counter 主动找反例。避免把“不能用目标标签”只塞进英文关键词。先列许可信息、禁用信息和成本，逐篇读原句核查否定和阶段。不要用测试集调参。

## 2. 分两步检索，手递提示词

```bash
rh atlas borrow --brief scratch/borrow/issue.json --json
rh atlas show atlas:123 --json
# 根据真实缺口改写 gap，必要时换一条 far。生成一次网页任务包。
rh web build --mode crossdomain --brief scratch/borrow/issue.json
```

若缺口明确，合并执行 `rh atlas borrow --brief scratch/borrow/issue.json --web --json`。研究员要借鉴论文或设计方法时，默认给可直接复制的 FULL_PROMPT.md 路径及任务号，打开核对脱敏、假设与限制，说明网页端尚未执行。除非指定只做本地，无需人再追问 Prompt。不给网页模型本地候选排序，以便独立发现未获奖研究。补充论文只收任务包清单内的正式顶会主会和顶刊研究论文。

同时检查 `candidates` 的三路题摘 BM25 首位和 `method_order` 的前几名。后者独立融合关键词、题摘向量和操作句向量，单列完整顺序。按编号去重，查 `semantic_extras` 的证据，缺原文就用 `rh atlas show` 展开。用 `counter_search` 找真正反例、`project_candidates` 查已保留的本地档案。注意同榜高位不代表有效，两个榜不一致时更要比较成立条件。`check_conditions` 只截取原句，不自动判定合规。反例检索命中也可能是正例。用 `show` 展开完整摘要和链接。首次若全是近邻或同一机制，换一个远领域的对象名和动词再查一次。例如把“找参考图”改写成“按输入选择互补的示例”，又可问“如何估计增添一条上下文的边际回报”。同时寻找简单的去除操作或自然实验。两个领域用同一损失名不等于可迁移。

### 从整体任务走到可替换的步骤

只看主任务名常会漏掉真正的借鉴。先把当前方法拆为输入、表征、更新、选择、反馈和评估，锁定哪个环节需要替换。为其写一个局部输入输出契约，删去领域名再搜一次。例如“昂贵的黑箱优化”可拆成“从少量表格行中预测下一个候选的收益和不确定性”。“多人动作分割”可拆成“多个输入流如何长期存下各自状态并选择性互相更新”。这些是检索假设，不能据此声称已证实根因。若同一痛点存在两种解释，分别提问并主动找能排除其中一种的证据。

有实验反馈时，把当前已知、损失、保护指标、可逆的最小改动和更简单替代写入已有问题链。若获授权整理追问，使用 `rh why new --parent Q001 --from EXP-001,WR-002 --route transfer` 及完整问题字段，保留失败分支。复用旧节点，不重复建相同问题。只问建议时不写入。没有前置实验可直接用假设起步。若新步骤只修补上一步的副作用，始终和撤销上一步对照，保留原始起点。若额外复杂度不值、需不可用信号或原收益丢失，回退到上一个可用节点。不要从一条命中自动决定立项。不同项目只共享公开来源和索引，本地证据、实验和判断在各自项目中留存。

## 3. 把少量候选翻译给研究员

按最小操作合并同类论文，先看证据和约束，再看荣誉。最多挑三项，每项覆盖以下内容。

1. 原问题与原操作，标出出处、实际阅读深度，以及原文的节、公式或表。只看摘要标 `abstract-only`，不能据此承诺复现、成本或效果。未核验标 `verify_pending`，不用于论证。
2. 明确原对象、动作、优化目标、反馈信号各对应本项目什么，保留哪条关系。给直接可用、只借局部、反证、未知之一，并说明最可能断掉的前提。不能越过目标信息、标签、数据、计算预算等界限。
3. 说清相对不加模块或更简单方法的不同预测、最小单变量检查、保护原收益的指标与放弃条件。只提出方案，不擅自换协议、拍板或开跑。没有值得推荐的就说明缺口。
4. 研究员带回网页回复后用 `rh web save-reply`、`rh web ingest`。检查 SUSPECTS.md 和 papers.jsonl，另核官方页面是否为同题同年、主会轨道、正式发表。新候选停在待选。不得借 deepread、导入或卡片绕开。选中后按 `method-cards` 核原文方法与实验，缺证据用 `rh lit deepen`。迁移推测和原文事实分开，跟踪之后验证成功或失败的原因。召回时有用的卡片留在项目中。

## 4. 可选索引与降级

`borrow` 读 `methods_core`（经核定的名单视图，字段 paper_id、title、abstract），不扩到所有被接收论文。没有该名单时保留网页包流程，可用 `rh atlas transfer` 找线索再人工核定。无向量或名单变更时自动回退同池 BM25，过期向量不会用于排序。索引不存 PDF。复建仅需运行 `rh atlas borrow-index --threads 8`。使用当前 Python 的可选依赖或用户专属目录 `~/.research-atlas/borrow-model/packages`。本机验证版本为 numpy 2.2.6、onnxruntime 1.22.1 和 tokenizers 0.21.4。模型来自 [BAAI 发布的固定版本](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a)，取 `onnx/model.onnx` 和 `tokenizer.json` 放入 `$RH_ATLAS_HOME/borrow-model/`，也可设 `RH_BORROW_MODEL` 指定目录。文件哈希校验见 `rh/atlas/borrow.py`。不需要训练、联网查询或全库生成式阅读。
