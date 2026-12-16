# 体检镜头库（索引）

250 条通用条目，来自旧版经验库。用法：`./bin/lab lens 关键词` 搜，或在下面按类别找，再打开 `toolkit/<id>.md`。
每条有：什么时候用、最小做法、看什么信号、常见误读。

> 状态：全部是“种子”，其中大部分只依据论文题目和摘要整理、没有逐篇读原文核实。用它来**想角度**没问题；引用出处或照搬做法前，先核实原文（见 `toolkit/VERIFY_TODO.md`）。

## 体检镜头（从哪个角度看数据、模型、评测）（120）

**不变性与扰动**：[行为测试：最小功能 / 不变性 / 方向性三类测试](lens.behavioral-tests.md)；[退化扫描：按强度分级加噪声、模糊、压缩、亮度变化](lens.corruption-sweep.md)；[动作还是静态背景](lens.frame-shuffle.md)；[点集排列不变性](lens.point-permute.md)；[点提示偏移几像素会怎样](lens.prompt-location.md)；[等义问题答案会变吗](lens.prompt-paraphrase.md)；[尺度与分辨率扫描：训练和测试的目标大小一致吗](lens.resolution-scale-sweep.md)；[近邻名次对微小移动敏感吗](lens.retrieval-jitter.md)

**优化与损失曲面**：[局部敏感性是否集中于少数方向](lens.flat-direction.md)；[新旧目标的梯度方向是否冲突](lens.gradient-conflict.md)；[两个解之间有没有损失高墙](lens.head-interpolation.md)；[哪些样本拿走更新预算](lens.loss-concentration.md)；[随机扰动增强了什么](lens.noise-direction.md)；[均方舍入误差能预测任务损失吗](lens.rounding-sensitive.md)；[曲率比较是否依赖参数尺度](lens.scale-sharpness.md)；[头类一步会损害尾类吗](lens.tail-step.md)

**分布偏移与迁移**：[在线上还是线外：分布内与分布外精度的线性关系](lens.accuracy-on-the-line.md)；[批次效应量化：借单细胞组学的指标衡量来源混杂](lens.batch-effect-metrics.md)；[留一来源：每次拿出一个来源做测试](lens.leave-one-domain-out.md)；[相同内容换来源](lens.matched-domain.md)；[新类别还是新外观](lens.novelty-ring.md)；[验证集偏爱的方案会反转吗](lens.selection-inversion.md)；[少量标注补了多少缺口](lens.support-saturation.md)；[迁移方向是否对称](lens.swap-sources.md)

**增强副作用**：[颜色扰动跨过类别边界吗](lens.color-validity.md)；[裁剪后标签还成立吗](lens.crop-retention.md)；[相同增强参数带来任务捷径吗](lens.episode-sharing.md)；[翻转改变了方向词吗](lens.flip-direction.md)；[遮挡形状会改变难度吗](lens.mask-layout.md)；[混合图像是否对应混合语义](lens.mix-geometry.md)；[删点对细部是否不公平](lens.point-drop.md)；[逐帧增强制造假运动吗](lens.temporal-jitter.md)

**捷径与混杂**：[前景/背景拆分：只给背景，模型还能猜对吗](lens.background-shortcut.md)；[边框能识别来源吗](lens.border-identifier.md)；[只给句首能猜中属性吗](lens.caption-prior.md)；[聪明汉斯排查：批量看归因，找模型集体在看的“怪地方”](lens.clever-hans-attribution.md)；[来源指纹：表征里能读出“来自哪家机构/哪台设备/哪批数据”吗](lens.site-signature.md)；[最差子群：平均精度高，但某个“属性 × 类别”组合是不是很差](lens.spurious-group.md)；[支持集与查询共享身份](lens.support-identity.md)；[线索冲突：纹理和形状说法不一致时，模型信谁](lens.texture-shape-conflict.md)

**推理与决策**：[长度限制伪装成推理错误吗](lens.decode-length.md)；[近似索引损失在哪里](lens.index-approximation.md)；[预测依赖先前批次吗](lens.stream-carry.md)；[抑制是否误删近邻目标](lens.suppression-crowd.md)；[校准是否偷偷改了决策](lens.temperature-rank.md)；[阈值附近有稳定区间吗](lens.threshold-plateau.md)；[追踪记忆保留多久有益](lens.tracking-memory.md)；[增强投票是否互相抵消](lens.tta-vote.md)

**数据与标签**：[数据地图：哪些样本容易、哪些模糊、哪些学不会](lens.data-cartography.md)；[近邻泄漏延伸多远](lens.duplicate-radius.md)；[标签体检：错标、歧义样本有多少，集中在哪些类](lens.label-noise-audit.md)；[重建目标是不是太容易](lens.masked-target.md)；[泄漏体检：测试集里有没有训练集的近重复或同一个体](lens.near-duplicate-leakage.md)；[一个描述对应几幅正确图](lens.pair-collision.md)；[低置信是错标还是困难](lens.uncertain-vs-wrong.md)；[未知类有没有被当背景](lens.unseen-overlap.md)

**标注协议与分歧**：[稀疏点是否避开边缘](lens.annotation-density.md)；[标准答案是否唯一](lens.answer-ambiguity.md)；[框紧松改变了谁的分数](lens.box-policy.md)；[图库漏标多少正例](lens.plural-positive.md)；[标注者差异能否解释子群](lens.rater-split.md)；[复核样本偏向明显错误吗](lens.review-selection.md)；[缺标是否等同负例](lens.unknown-negative.md)；[同义词合并是否吞掉区别](lens.vocabulary-collapse.md)

**校准与不确定性**：[边界的不确定性可靠吗](lens.boundary-trust.md)；[校准体检：模型说 90% 把握时，真的有 90% 对吗](lens.calibration.md)；[谁最容易被高估](lens.group-calibration.md)；[未知物体会被自信误认吗](lens.open-set-score.md)；[检索能拒绝无匹配查询吗](lens.retrieval-abstain.md)；[拒识曲线：只让模型回答有把握的样本，风险能降多少](lens.selective-prediction.md)；[短答案是否天然更自信](lens.sequence-trust.md)；[覆盖相同，候选集变宽了吗](lens.set-width.md)

**特征归因与反事实**：[属性属于哪个对象](lens.attribute-binding.md)；[控制一个属性牵动了哪些其他属性](lens.latent-coupling.md)；[不同特征维度共享同一热图吗](lens.latent-specificity.md)；[解释提到的条件真的必要吗](lens.minimal-edit.md)；[关键点只是稀疏点吗](lens.point-importance.md)；[移除显著区的效果来自填充值吗](lens.replace-not-delete.md)；[证据能区分前两名吗](lens.retrieval-counterpart.md)；[易懂的规则付出了什么代价](lens.rule-fidelity.md)

**表征几何**：[注意力与特征伪影：有没有少数“异常高范数”的 token 或通道](lens.attention-artifacts.md)；[局部曲面是否保真](lens.edge-bend.md)；[有效秩与维度坍缩：表征是否只用了很少几个方向](lens.effective-rank.md)；[少数样本垄断近邻](lens.hub-load.md)；[邻居审计：嵌入空间里每个样本的近邻是谁](lens.neighborhood-audit.md)；[带对照的探针：表征里“有”某信息，还是探针自己学会了](lens.probe-with-control.md)；[一个类别需要几个中心](lens.prototype-count.md)；[表征相似度：两个模型、两层、两个来源的表征有多像](lens.representation-similarity.md)

**规模与数据量**：[校准池需要多大](lens.calibration-size.md)；[多看几帧有用吗](lens.context-ceiling.md)；[数据量曲线：加数据能不能解决，还要加多少](lens.data-scaling-curve.md)；[标注张数等于多样性吗](lens.effective-shot.md)；[多放示例是否挤掉关键信息](lens.example-budget.md)；[图库扩大时何处退化](lens.gallery-growth.md)；[点数瓶颈在哪](lens.point-budget.md)；[新增数据帮了哪些类别](lens.tail-coverage.md)

**训练动态**：[在线更新会偏向最近一批吗](lens.adaptation-drift.md)；[疑似噪声何时被记住](lens.early-noise-fit.md)；[遗忘事件：哪些样本学会了又忘掉](lens.forgetting-events.md)；[不同快照在丢失哪些模式](lens.generator-fluctuation.md)；[旧任务会自己恢复吗](lens.old-task-rebound.md)；[精度损失何时出现](lens.quantization-step.md)；[尾类何时停止进步](lens.rare-learning.md)；[平滑后哪些间距变窄](lens.smooth-margin.md)

**评测口径**：[定位误差是否被宽松匹配掩盖](lens.detection-overlap.md)；[格式还是语义导致失分](lens.exact-vs-semantic.md)；[逐帧成功掩盖整段断轨吗](lens.frame-vs-track.md)；[低比特省下了多少实际时间](lens.latency-scope.md)；[指标体检：这个指标衡量的是我们真正关心的东西吗](lens.metric-sanity.md)；[大物体是否支配评价](lens.pixel-vs-instance.md)；[随机性体检：差异是不是比随机种子带来的波动还小](lens.seed-variance.md)；[模型是否偷看了任务编号](lens.task-id-oracle.md)

**错误结构**：[混淆结构：错误集中在哪些类别对，是否沿某种层级或连续谱](lens.confusion-structure.md)；[图文冲突时听谁的](lens.cross-modal-conflict.md)；[漏检发生在哪一步](lens.detection-waterfall.md)；[错误重叠：不同 baseline 错的是不是同一批样本](lens.error-overlap.md)；[短暂消失后谁丢失身份](lens.identity-reentry.md)；[错误集中在物体交界吗](lens.point-edge-fail.md)；[错误切片发现：自动找出模型系统性失败的子群](lens.slice-discovery.md)；[长尾错向哪里流](lens.tail-to-head.md)

## 好论文从现象抓到问题的模式（25）

- [大家忽略的伪影，其实是一个机制](pattern.artifact-is-mechanism.md)
- [一个人人默认的前提，在某个条件下不成立](pattern.assumption-falsified.md)
- [基准上的进步在真实条件下不成立](pattern.benchmark-gap.md)
- [从图文共现追到偏差放大](pattern.caption-amplify.md)
- [从逼真样本追到条件失效](pattern.condition-ignored.md)
- [反常退化：本该更好的设置反而更差，且不是过拟合](pattern.degradation-diagnosis.md)
- [从总体劣化追到获益子群](pattern.domain-rescue.md)
- [从平均失效追到特定支持样本](pattern.episode-outlier.md)
- [从标准题高分追到遵循约束](pattern.instruction-switch.md)
- [从遗忘追到任务顺序](pattern.interference-chain.md)
- [训练信号被大量容易样本淹没](pattern.loss-dominated-by-easy.md)
- [从最终漏检追到候选可达性](pattern.missed-before-score.md)
- [从单帧高分追到伪时序](pattern.motion-causality.md)
- [从疑似噪声追到缺失分类规则](pattern.noise-as-boundary.md)
- [从好看的解释追到预测依赖](pattern.plausibility-gap.md)
- [从相同准确率追到复核负担](pattern.precision-burden.md)
- [从模型缩小追到转换开销](pattern.quantization-budget.md)
- [从强微调追到弱读出](pattern.readout-capacity.md)
- [从排序收益追到召回上限](pattern.rerank-ceiling.md)
- [证明模型走了捷径，再用最小改动逼它走正路](pattern.shortcut-exposed.md)
- [从小部件消失追到采样](pattern.sparse-detail.md)
- [在大量数据上观察到一个简单统计规律，把它变成先验](pattern.statistic-becomes-prior.md)
- [认真调好的老方法打败了新方法：问题出在评测而非结构](pattern.strong-baseline-reveals.md)
- [从尾类均值追到最常见漏项](pattern.tail-cost.md)
- [从高重叠追到结构断裂](pattern.thin-component.md)

## 常见的简单修复（判断“简单修复够不够”时要真跑）（27）

- [固定小型回放缓存](fix.anchor-replay.md)
- [增强组合：颜色、几何、混合类增强](fix.augmentation-battery.md)
- [等类预算重拟合分类头](fix.balanced-head.md)
- [固定答案格式](fix.canonical-answer.md)
- [平均等义模板](fix.caption-templates.md)
- [过滤孤立小区域](fix.component-filter.md)
- [深度集成：多个随机种子模型平均](fix.deep-ensembles.md)
- [特征对齐与梯度反转](fix.domain-alignment.md)
- [限制解释规则复杂度](fix.explanation-depth.md)
- [固定非关键层噪声](fix.fixed-noise.md)
- [输入归一化：直方图匹配、标准化、颜色/强度归一化](fix.input-normalization.md)
- [只重训最后一层：用平衡的小数据重训分类头](fix.last-layer-retrain.md)
- [仅恢复输出层精度](fix.mixed-precision-head.md)
- [统一图库和查询归一化](fix.normalized-gallery.md)
- [换读出池化](fix.pool-choice.md)
- [扩展候选截断上限](fix.pre-nms-limit.md)
- [尺度对齐：按物理尺寸重采样、测试时调分辨率](fix.resolution-alignment.md)
- [重加权与重采样：类别平衡、logit 调整](fix.reweight-resample.md)
- [向训练总体中心收缩](fix.shrink-prototype.md)
- [小幅标签平滑对照](fix.smooth-baseline.md)
- [每来源等权](fix.source-balanced.md)
- [温度缩放：一个参数修校准](fix.temperature-scaling.md)
- [测试时适配：重估归一化统计量、熵最小化](fix.test-time-adaptation.md)
- [只补短时断轨](fix.track-gap-fill.md)
- [把 baseline 调好：学习率、训练长度、分辨率、预训练权重](fix.tune-the-baseline.md)
- [固定先验校正](fix.validation-prior.md)
- [按空间网格均衡取点](fix.voxel-equal.md)

## 分析工具（尤其是别的领域成熟的）（31）

- [逐通道饱和图](tool.activation-clips.md)
- [分歧样本的性能上下界](tool.agreement-bounds.md)
- [一对一匹配台账](tool.assignment-table.md)
- [归因排名稳定区间](tool.attribution-rank.md)
- [批次效应指标工具箱（来自单细胞组学）](tool.batch-effect-metrics.md)
- [能力与测试类型交叉表](tool.behavior-grid.md)
- [自助法置信区间与配对检验](tool.bootstrap-ci.md)
- [归一化错误流向图](tool.confusion-flow.md)
- [匹配反例检索](tool.counterexample-pairs.md)
- [条件内外距离表](tool.diversity-pairs.md)
- [参考来源距离分位尺](tool.domain-distance.md)
- [降维可视化：t-SNE / UMAP 只看邻域，不看距离与簇大小](tool.embedding-viz-with-care.md)
- [对齐失败前后的时间轴](tool.failure-timeline.md)
- [按层对齐更新方向](tool.gradient-sign.md)
- [影响追踪：哪些训练样本导致了这个预测](tool.influence-tracing.md)
- [邻域存活曲线](tool.layer-neighbor.md)
- [图文交叉检索矩阵](tool.modality-matrix.md)
- [覆盖缺口定位](tool.noncoverage-map.md)
- [失联时长分布](tool.occlusion-duration.md)
- [把概率误差拆为校准与区分](tool.probability-decomposition.md)
- [示例顺序敏感度](tool.prompt-order.md)
- [互为近邻率](tool.reciprocal-gallery.md)
- [局部残差扫描](tool.residual-neighborhood.md)
- [细部尺度相对采样间距](tool.resolution-skin.md)
- [排序分歧清单](tool.retrieval-discord.md)
- [生成样本近复制核查](tool.retrieval-nearcopy.md)
- [归因方法自检：随机化模型或标签后归因图还一样吗](tool.saliency-sanity.md)
- [按距离球壳统计局部结构](tool.shell-profile.md)
- [支持集留一敏感度](tool.shot-jackknife.md)
- [有符号边界距离](tool.signed-distance.md)
- [阶段与任务成绩矩阵](tool.transfer-table.md)

## 分析陷阱（24）

- [被文献框住：读了前人怎么做，就只会想到同样的做法](pitfall.anchored-by-literature.md)
- [只展示挑出的生成样例](pitfall.best-sample.md)
- [用自身预测清洗自身考题](pitfall.circular-clean.md)
- [选项增加被误认为遗忘](pitfall.class-expansion.md)
- [参数位宽没有计入额外存储](pitfall.compressed-bytes.md)
- [空图约定左右结论](pitfall.empty-mask.md)
- [坐标原点泄露场景](pitfall.frame-origin.md)
- [冻结权重仍在写统计](pitfall.frozen-state.md)
- [在线结果看到了未来](pitfall.future-frames.md)
- [遮挡图本身越界](pitfall.intervention-shift.md)
- [选项文本泄露答案](pitfall.language-only.md)
- [缺类折被静默忽略](pitfall.macro-empty.md)
- [平均值掩盖切片：总体变好但关键子群变差](pitfall.mean-hides-slices.md)
- [真值裁剪掩盖检测损失](pitfall.oracle-crops.md)
- [从二维降维图读出簇和距离](pitfall.overreading-2d-plots.md)
- [把归因图当成解释](pitfall.saliency-as-explanation.md)
- [查询本身在图库](pitfall.self-hit.md)
- [单次运行下结论](pitfall.single-seed.md)
- [划分单位错误：同一个体、同一场景、同一视频跨了训练和测试](pitfall.split-unit-leakage.md)
- [增强样本让尾类看似充足](pitfall.tail-counting.md)
- [用目标域挑了最有利的轮次](pitfall.target-pick.md)
- [改写题跨集合重复](pitfall.template-reuse.md)
- [在测试集上做了选择：调参、选模型、选阈值、选切片](pitfall.test-set-tuning.md)
- [归一化借用了查询批](pitfall.transductive-centering.md)

## 实验协议（23）

- [盲查标注冲突](protocol.audit-blind.md)
- [先盲想，后对照文献](protocol.blind-then-literature.md)
- [匹配提示信息量](protocol.click-budget.md)
- [每条流从相同状态出发](protocol.continual-reset.md)
- [统一候选与匹配预算](protocol.detector-alignment.md)
- [设备实测计时](protocol.device-warmup.md)
- [共用任务清单](protocol.episode-bank.md)
- [解释的负对照](protocol.explain-negative.md)
- [一轮探索：多生成、去重、两两比较、挑多样的](protocol.exploration-round.md)
- [固定头中尾划分](protocol.frequency-bins.md)
- [统一表示读出预算](protocol.frozen-readout.md)
- [源内模拟未见来源](protocol.held-domain.md)
- [最小对照：一次只改一件事](protocol.minimal-pair.md)
- [公平缺模态评估](protocol.modality-drop.md)
- [简单修复全家桶：痛点第③条的标准做法](protocol.naive-fix-battery.md)
- [配对随机生成](protocol.paired-latent.md)
- [跑前写预期：没有预期就没有意外](protocol.preregister-expectation.md)
- [提示词与评分器分离](protocol.prompt-freeze.md)
- [按查询实体成组比较](protocol.query-family.md)
- [刚体变换一致性](protocol.rigid-consistency.md)
- [两个 baseline 同向复现](protocol.two-baseline-replication.md)
- [锁定误判代价](protocol.utility-lock.md)
- [按视频源隔离片段](protocol.video-partition.md)
