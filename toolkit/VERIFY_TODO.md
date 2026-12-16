# 待办：把镜头库从“读了摘要”升级到“读过原文”

旧版经验库的 250 条大多只依据论文题目和摘要整理。这是一件适合 Codex（Sol）慢慢做的苦力活，不急，也不阻塞任何实验。

## 每条怎么核
1. 打开条目 `sources` 里的论文原文（全文，不是摘要）。
2. 核对：论文真的提出或使用了这个做法吗？「最小做法」「看什么信号」和原文一致吗？出处的会议和年份对吗（`./bin/lab lit verify` / `./bin/lab papers`）？
3. 改条目：在 front matter 里把 `status: seed` 改成 `status: verified`，加一行 `checked: 日期 · 读了哪几节`；内容有出入就直接改正文，并在末尾写「更正：……」。找不到原文或原文不支持的，改成 `status: needs_check` 并写明原因。
4. 每批 20 条，做完运行 `python3 -m unittest tests.test_toolkit` 和 `./bin/lab sync -m "镜头库核实 第 N 批"`。

## 抽查
每批做完，请 Gemini 抽 3 条看看：核实后的说法是不是更准了，有没有把有用的经验删得太干。

## 可以直接发给 Codex 的话
> 按 toolkit/VERIFY_TODO.md 核实镜头库，这次做 lens 开头的前 20 条。用 Sol 模型；每条必须读原文；读不到就标 needs_check，不要凭摘要补。
