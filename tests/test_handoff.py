"""Every message to an author stands alone in a new conversation, makes it search five ways, carries
the local facts it cannot see, and leaves room to disagree. Web replies are pasted whole, search log
and all; only the plan is kept in view."""
import contextlib
import io
import json
from unittest.mock import patch

from rh import consult, handoff, ledger, relay
from rh.dashboard.server import Views
from rh.util import RHError, write_json
from tests.test_consult import GOOD_REPLY
from tests.test_gradients import fixture, sample_reply
from tests.test_relay import RelayCase

# Shaped like a real deep-research paste: a status log before the answer, a hand-written prompt's
# headings ("序号 | 实际查询词 | 路线"), a paper table and a code table between the sections.
WEB_PASTE = """正在研究网站…
已浏览 47 个网站
思考过程：先确认汇总位置的来历，然后……
E1 这行属于思考过程，不是方案

### 第一印象
检索前我以为汇总位置够用；读到同条件对照后改变了看法。

### 检索记录
实际检索日 2026-12-15。

| 序号 | 实际查询词 | 路线及检索站点 | 发现或排除理由、关联论文编号 |
| --- | --- | --- | --- |
| 1 | class token versus average pooling frozen | 通用 · arXiv | P01 |
| 2 | register tokens attention artifacts | 通用 · OpenReview | P02 |
| 3 | linear probe protocol same weights readout | 同条件 · 论文库 | P03 |
| 4 | k-NN evaluation readout ablation | 同条件 · 论文库 | 排除：只换了模型 |
| 5 | public dataset patient split duplicates | 数据 · Zenodo | 找到两套公开数据 |
| 6 | dataset pretraining overlap audit | 数据 · 论文库 | P04 |
| 7 | official repo feature extractor return | 代码 · GitHub | K01 |
| 8 | eval script default pooling | 代码 · GitHub | K02 |
| 9 | population coding readout neuroscience | 跨领域 · 论文库 | P05 |
| 10 | remote sensing sparse target pooling | 跨领域 · 论文库 | 零命中 |
| 11 | citing works of P01 contrary result | 补查 · 引文 | P06 |

### 原文与反证
| 编号 | 英文原题 | 年份与出处 | 原文网址 | 路线 | 阅读深度 |
| --- | --- | --- | --- | --- | --- |
| P01 | A Study of Readouts | 2021 · ICCV | https://papers.example.org/p01 | 通用 | [读过原文] |
| P03 | Probing Frozen Features | 2023 · NeurIPS | https://papers.example.org/p03 | 同条件 | [读过原文] |
| P05 | Population Readout | 2019 · 期刊 | https://papers.example.org/p05 | 跨领域 | [只看了摘要] |

| 编号 | 对应论文 | 官方代码或配置网址 | 版本、文件及函数 | 能确认的事实与未知项 |
| --- | --- | --- | --- | --- |
| K01 | P01 | https://code.example.org/k01 | v1 · model.py · forward | 默认返回汇总位置 |

### 痛点与方向
#### D1 最值得检验的判断
- 一句话：大家默认只读汇总位置，可能丢了局部线索。
- **为什么可能是痛点（串起最强支持与最强反证）**：
  P03 在同条件对照里看到平均读出更好。
- 参考：P01、P03

### 实验建议
#### E1 同一权重只换读出
- 一句话：同一冻结模型，比较汇总位置和平均读出。
- 为什么做：P03 的结论还没在本领域验证。
- 大概怎么做：1）抽两种特征 2）各训一个线性分类器 3）按病人汇总比较
- 看到什么算意外：平均读出在病人级明显更好。
- 参照做法：沿用 P03 的线性探针协议，只换读出位置（K01 的默认返回值）。
- 来自哪一路：研究员点名
- 胆量：稳妥
- 代价：两小时，单卡
- 参考：P03

**实验 E2：跨领域的群体读出**
- 一句话：借神经科学的群体读出，看局部特征的分布能不能补上汇总位置。
- 为什么做：P05 说明分布比均值携带更多信息。
- 大概怎么做：1）取局部特征 2）算分布统计 3）和汇总位置比
- 看到什么算意外：分布统计在小类上明显更好。
- 参照做法：P05 的群体编码分析；我们换成局部特征。
- 来自哪一路：大胆尝试
- 胆量：大胆
- 代价：三小时，单卡
- 参考：P05

### 依赖的外部结果
| 外部说法 | 出处与可信度 | 我们测过吗 | 本轮怎么处理 |
| --- | --- | --- | --- |
| P03 报告平均读出更好 | NeurIPS，有代码 | 没测过 | E1 直接验证 |

### 时间预算
两张卡并行，本轮合计 180 分钟。

### 术语小抄
- 汇总位置：模型为整张图准备的那个总结向量
- 线性探针：冻结模型，只训一层线性分类器

### 我不确定的地方
P05 的结论能否迁移还不清楚。

### 给本地助手的提醒
请核对 K01 的默认返回值。

参考来源
1. 某网站 https://example.org/noise
"""


class RealReplyTest(RelayCase):
    def test_summaries_and_end_notes_are_not_queries_or_papers(self):
        pasted = WEB_PASTE.replace("实际检索日 2026-12-15。", "* 实际检索日 2026-12-15。\n* 自报 [读过原文] 2 篇")
        pasted = pasted.replace("### 原文与反证", "- 路线小结：还没找到更多比较。\n### 原文与反证（[只看了摘要] 1 篇）")
        url = "https://papers.example.org/" + "x" * 210 + ".pdf"
        pasted = pasted.replace("https://papers.example.org/p01", "[%s](%s)" % (url, url))
        for text in (pasted, pasted.replace("|", "\t")):
            p = consult.parse(text)
            self.assertEqual((p["searches"], p["read"], p["abstract"]), (11, 2, 1))
            self.assertIn(url, p["refs"]["P01"])

    def test_one_query_cannot_cover_two_lanes_or_hide_in_the_total(self):
        unbalanced = GOOD_REPLY.replace("| 8 | 代码 |", "| 8 | 文献 |")
        p = consult.parse(unbalanced)
        self.assertEqual(p["searches"], 10)
        self.assertEqual(p["lane_counts"]["代码"], 1)  # the site and result still mention code
        self.assertTrue(any("代码" in issue and "至少 2 次" in issue for issue in consult.quality(p)))
        duplicate = GOOD_REPLY.replace("feature extractor return value", "OFFICIAL    eval script readout")
        p = consult.parse(duplicate)
        self.assertEqual((p["searches"], p["lane_counts"]["代码"]), (9, 1))

    def test_a_long_web_paste_yields_the_plan_and_its_references(self):
        parsed = consult.parse(WEB_PASTE)
        self.assertEqual(sorted(parsed["items"]), ["D1", "E1", "E2"])
        self.assertEqual(parsed["searches"], 11, parsed["queries"])
        self.assertIn("class token versus average pooling frozen", parsed["queries"])
        self.assertEqual(parsed["lanes"], [name for name, _ in handoff.LANES])
        self.assertIn("https://papers.example.org/p03", parsed["refs"]["P03"])
        self.assertIn("K01", parsed["refs"])
        e1 = parsed["items"]["E1"]
        self.assertIn("P03 的线性探针", e1["fields"]["precedent"])
        self.assertEqual(len(e1["steps"]), 3)
        self.assertTrue(parsed["items"]["E2"]["bold"])
        self.assertNotIn("原文与反证", parsed["items"]["E1"]["text"])  # tables after an item stay out of it
        self.assertNotIn("参考来源", parsed["items"]["E2"]["text"] + parsed["sections"].get("给本地助手的提醒", ""))
        self.assertEqual(consult.quality(parsed), [])
        d1 = parsed["items"]["D1"]["fields"]
        self.assertEqual(d1["why"], "P03 在同条件对照里看到平均读出更好。")
        self.assertNotIn("P03", d1["plain"])
        digest = handoff.plan_digest(parsed["items"], parsed["refs"], parsed["sections"])
        self.assertIn("P03：", digest)
        self.assertNotIn("实际查询词", digest)  # the search log is not part of the plan
        self.assertNotIn("P02", digest)  # only what the plan cites

    def test_lazy_replies_are_told_which_lanes_and_precedents_are_missing(self):
        lazy = GOOD_REPLY.replace("- 参照做法：没找到先例，查过 color jitter readout stability。\n", "")
        lazy = "\n".join(x for x in lazy.splitlines() if "| 代码 |" not in x and "| 数据 |" not in x)
        issues = consult.quality(consult.parse(lazy))
        self.assertTrue(any("数据、代码" in x for x in issues), issues)
        self.assertTrue(any(x.startswith("E2 没写“参照做法”") for x in issues), issues)


class FreshConversationTest(RelayCase):
    dispute = dict(id="E2", stance="disagree", kind="uninterpretable", advisor_view="随机改颜色",
                   local_view="随机抖动可能改变了形态线索", question="颜色扰动用随机抖动，还是真实来源差异？")

    def facts_fixture(self):
        write_json(self.project / "research/data-checks.json", {"set-a": dict(
            id="set-a", name="公开集甲", version="v1 · 2020", scope="单张图 · 1,000 张 · 5 类", group="无病人键",
            facts="许可 CC BY 4.0", limit="发现 12 组重复，与预训练数据可能重叠", sources={}, manifests={}, aliases=[])})

    def test_researcher_named_datasets_precede_unrelated_and_repeat_audits(self):
        def audit(name, v):
            return dict(name=name, version=v, group="图", limit="无患者键", scope="分类",
                        aliases=[], changed=[], version_mismatch=False)
        checks = [audit("普通图片库", "v1"), audit("优先图片库", "v1"), audit("优先图片库", "v2")]
        with patch("rh.datachecks.find", return_value={"checks": checks}):
            rows = consult._local_data(self.project, words=[{"text": "优先图片库"}])
        self.assertIn("优先图片库（v1", rows[0])
        self.assertIn("普通图片库", rows[1])
        self.assertIn("优先图片库（v2", rows[2])

    def test_every_generated_message_passes_its_own_checklist(self):
        p = self.project
        self.facts_fixture()
        c = consult.build(p, self.round, facts="研究员说：病人级数据只有一套\n本机两张卡，单次一到两小时")
        prompt = consult.detail(p, c["id"])["prompt"]
        self.assertEqual(handoff.lint(prompt, "plan"), [])
        for needle in ("全新的对话", "研究员说：病人级数据只有一套", "公开集甲", "发现 12 组重复", "参照做法", "五路", "搜索日志"):
            self.assertIn(needle, prompt)
        self.assertTrue((p / c["dir"] / "brief.json").is_file())

        consult.save_reply(p, c["id"], GOOD_REPLY.replace("- 参照做法：没找到先例，查过 color jitter readout stability。\n", ""))
        b = relay.baton(p, c["id"])
        self.assertEqual(b["step"], 0)
        self.assertIn("新开一个 Gemini 对话", b["how"])
        self.assertEqual(handoff.lint(b["message"], "followup"), [])
        for needle in ("你上一版的方案", "#### E1 逐层读出对比", "研究员说：病人级数据只有一套", "附录：第一次交给你的任务说明全文"):
            self.assertIn(needle, b["message"])
        self.assertIn("E2 没写“参照做法”", b["short"])
        self.assertNotIn("附录", b["short"])  # the same-chat version is only the gaps

        consult.save_reply(p, c["id"], GOOD_REPLY)
        write_json(p / "scratch/review.json", dict(
            consult=c["id"], summary="方向认同，颜色那项的对照有分歧", strengths="逐层对比最可能撞出意外，颜色扰动是好的大胆尝试",
            local_facts=["研究员说：只关心病人级的结论", "公开集甲没有病人编号，只能按图划分"],
            items=[dict(id="D1", stance="adopt", note="作为主问题"), dict(id="E1", stance="adopt", note="照做"), self.dispute]))
        consult.review(p, c["id"], "scratch/review.json")
        letter = relay.baton(p, c["id"])["message"]
        self.assertEqual(handoff.lint(letter, "bounce"), [])
        for needle in ("研究员说：只关心病人级的结论", "公开集甲没有病人编号", "你的第一版方案", "#### E2 颜色扰动下的稳定性",
                       "它不一定对", "不讨好任何一方", "完整的新版本", "````markdown"):
            self.assertIn(needle, letter)
        body = letter.split("## 附录")[0]
        self.assertIn("实际查询词 | 在哪查", body)  # blank current template only
        self.assertNotIn("readout position frozen encoder", body)
        self.assertIn("每路至少 2 次", body)
        self.assertIn("合计至少 10 次", body)
        self.assertIn("- 参照做法：", body)
        self.assertTrue(handoff.lint(letter.replace("每路至少 2 次", "需要时补查", 1), "bounce"))

    def test_an_unsent_letter_can_be_rebuilt_with_more_facts(self):
        p = self.project
        c = consult.build(p, self.round)
        with self.assertRaisesRegex(RHError, "没有等研究员转发"):
            consult.rewrite_letter(p, c["id"])
        consult.save_reply(p, c["id"], GOOD_REPLY)
        write_json(p / "scratch/review.json", dict(
            consult=c["id"], summary="方向认同，颜色那项的对照有分歧", strengths="逐层对比最可能撞出意外，颜色扰动是好的大胆尝试",
            items=[dict(id="D1", stance="adopt", note="作为主问题"), dict(id="E1", stance="adopt", note="照做"), self.dispute]))
        consult.review(p, c["id"], "scratch/review.json")
        pd = consult.find(p, c["id"])
        (pd / "RETURN-1.md").write_text("# 本地助手的审稿意见\n请回应 E2。\n", encoding="utf-8")  # a letter in the old format
        b = relay.baton(p, c["id"])
        self.assertIn("rh consult letter %s" % c["id"], b["lint_fix"])
        out = consult.rewrite_letter(p, c["id"], facts="研究员说：只关心病人级的结论")
        self.assertEqual((out["letter"], out["facts"]), ("RETURN-1.md", 1))
        letter = (pd / "RETURN-1.md").read_text(encoding="utf-8")
        self.assertEqual(handoff.lint(letter, "bounce"), [])
        self.assertIn("研究员说：只关心病人级的结论", letter)
        self.assertEqual(json.loads((pd / "review-1.json").read_text())["local_facts"], ["研究员说：只关心病人级的结论"])
        self.assertEqual([f.read_text(encoding="utf-8") for f in (pd / "old").iterdir()], ["# 本地助手的审稿意见\n请回应 E2。\n"])
        self.assertNotIn("lint", relay.baton(p, c["id"]))
        self.assertEqual(consult.detail(p, c["id"])["status"], "returned")  # stances and state unchanged

    def test_followup_written_by_hand_is_checked(self):
        p = self.project
        (p / "scratch").mkdir(exist_ok=True)
        (p / "scratch/hand.md").write_text("请设计实验。研究员原话：……\n多查文献。\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = relay.main(["rules", "--check", str(p / "scratch/hand.md")])
        self.assertEqual(code, 1)
        for needle in ("新对话", "本地数据", "参照做法", "强制检索缺少这几路：做法、数据、代码、跨领域"):
            self.assertIn(needle, out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(relay.main(["rules", "--for", "bounce"]), 0)
        self.assertIn("留出博弈的空间", out.getvalue())

    def test_questions_for_the_researcher_are_plain(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        jargon = dict(self.dispute, question="Use stain jitter or real domain shift for the CLS readout robustness test?")
        write_json(p / "scratch/review.json", dict(
            consult=c["id"], summary="方向认同，颜色那项的对照有分歧", strengths="逐层对比最可能撞出意外，颜色扰动是好的大胆尝试",
            items=[dict(id="D1", stance="adopt", note="作为主问题"), dict(id="E1", stance="adopt", note="照做"), jargon]))
        self.assertTrue(consult.review(p, c["id"], "scratch/review.json")["returned"])  # technical is fine for the author
        consult.save_reply(p, c["id"], GOOD_REPLY)
        with self.assertRaisesRegex(RHError, "大白话"):
            consult.review(p, c["id"], "scratch/review.json")
        write_json(p / "scratch/review.json", dict(json.loads((p / "scratch/review.json").read_text()), items=[
            dict(id="D1", stance="adopt", note="作为主问题"), dict(id="E1", stance="adopt", note="照做"), self.dispute]))
        self.assertTrue(consult.review(p, c["id"], "scratch/review.json")["decisions_created"])

    def test_revisions_drop_items_and_the_board_gets_only_the_plan(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        second = GOOD_REPLY[:GOOD_REPLY.index("#### E2")] + "### 我不确定的地方\n仍不确定。\n"
        consult.save_reply(p, c["id"], second)
        parsed = consult.merged(consult.find(p, c["id"]))
        self.assertTrue(parsed["items"]["E2"]["absent"])
        self.assertFalse(parsed["items"]["E1"]["absent"])
        board = Views(p).dispatches()
        row = next(x for x in board["consults"] if x["id"] == c["id"])
        self.assertNotIn("sections", row["parsed"])
        self.assertEqual(row["parsed"]["searches"], 10)

    def test_revision_needs_its_own_searches_and_shows_current_text(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        revised = GOOD_REPLY[GOOD_REPLY.index("## 第一印象"):].replace("比较每一层两种读出方式的效果", "只比较中间层")
        revised = revised.replace("- 参照做法：没找到先例，查过 color jitter readout stability。\n", "")
        saved = consult.save_reply(p, c["id"], revised)
        self.assertTrue(any("检索记录只有 0 条" in x for x in saved["issues"]))
        self.assertTrue(any("E2 没写" in x for x in saved["issues"]))
        parsed = consult.merged(consult.find(p, c["id"]))
        self.assertNotIn("比较每一层两种读出方式的效果", parsed["items"]["E1"]["text"])
        self.assertIn("只比较中间层", parsed["items"]["E1"]["text"])


class HarvestFreshTest(RelayCase):
    def setUp(self):
        super().setUp()
        mocked = patch.object(ledger, "list_exps", return_value=fixture(self.round))
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_harvest_prompt_and_correction_stand_alone(self):
        p = self.project
        c = consult.build(p, self.line, results=True)
        self.assertEqual(handoff.lint(consult.detail(p, c["id"])["prompt"], "harvest"), [])
        consult.save_reply(p, c["id"], json.dumps(sample_reply(c)))
        write_json(p / "scratch/check.json", dict(consult=c["id"], summary="EXP-001 方向读反了",
                                                  items=[dict(exp="EXP-001", kind="fact", text="方向读反了")]))
        consult.check(p, c["id"], "scratch/check.json")
        letter = relay.baton(p, c["id"])["message"]
        self.assertEqual(handoff.lint(letter, "harvest_return"), [])
        for needle in ("你第一次交的 JSON", "回看 EXP-001", "原先预计相同", "不要为了迎合任何一方而改"):
            self.assertIn(needle, letter)
