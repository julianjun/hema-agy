"""Other people's results are a reference, our own runs are the evidence; a round is sized by its total
time, not by a count; the local assistant checks right and wrong, records facts after a run and leaves
the reading to the author."""
import json
import re
from unittest.mock import patch

from rh import consult, gradients, handoff, ledger, readable, relay, story
from rh.util import RHError, read_json, write_json
from tests.test_consult import GOOD_REPLY, card
from tests.test_gradients import fixture, sample_reply
from tests import test_relay
from tests.test_relay import RelayCase

DISPUTE = test_relay.BounceOnceTest.dispute

MANY = GOOD_REPLY.replace("### 依赖的外部结果", "".join(
    "#### E%d 第 %d 个便宜实验\n- 一句话：换一种读出看看。\n- 为什么做：很快就能看到。\n- 大概怎么做：1）抽特征 2）训分类器\n"
    "- 看到什么算意外：差别很大。\n- 参照做法：没找到先例，查过 readout %d。\n- 胆量：稳妥\n- 代价：约 10 分钟，单卡\n\n" % (k, k, k)
    for k in range(3, 12)) + "### 依赖的外部结果")


class PlanPromptTest(RelayCase):
    def test_the_prompt_ranks_our_runs_above_papers_and_sizes_the_round_by_time(self):
        p = self.project
        c = consult.build(p, self.round)
        prompt = consult.detail(p, c["id"])["prompt"]
        for needle in ("别人的结果只是参考，我们自己跑出来的才是证据", "oral、spotlight", "workshop", "能自己试就自己试",
                       "文献报告，未经本地验证", "本地结果也要连着做法读", "实验个数不设上限", "不超过 3 小时",
                       "不设下限", "不凑时长", "并行重叠的时间只算一次", "本轮合计 X 分钟",
                       "### 依赖的外部结果", "### 时间预算", "核实外部说法", "想法和值不值得做由你和研究员判断"):
            self.assertIn(needle, prompt)
        for gone in ("宁少勿滥", "3–5 个为宜", "一眼能看完", "目标约", "合计约", "2–3 小时"):
            self.assertNotIn(gone, prompt)
        self.assertEqual(handoff.lint(prompt, "plan"), [])

    def test_the_researcher_sets_the_round_length_once(self):
        p = self.project
        self.assertIn("不超过 3 小时，不设下限", self.cli("relay", "budget"))
        self.assertIn("不超过 2 小时", self.cli("relay", "budget", "1–2", "小时"))
        self.assertEqual(consult.round_hours(p), "1–2 小时")
        self.assertIn("不超过 2 小时", self.cli("relay", "rules", "--for", "plan"))
        prompt = consult.detail(p, consult.build(p, self.round)["id"])["prompt"]
        self.assertIn("不超过 2 小时", prompt)
        self.assertNotIn("不超过 3 小时", prompt)
        with self.assertRaises(RHError):
            consult.set_round_hours(p, "很久")

    def test_later_rounds_follow_a_named_focus_or_find_their_own_leads(self):
        first = consult.round_task(True, 1)
        later = consult.round_task(False, 3)
        self.assertIn("第一轮", first)
        for needle in ("第 3 轮", "点名了要追的现象", "没有点名", "不要被上一轮框住", "能用小实验核实的外部说法", "不限个数"):
            self.assertIn(needle, later)

    def test_custom_ceiling_keeps_informative_controls_and_counts_only_elapsed_time(self):
        p = self.project
        self.cli("relay", "budget", "6", "小时")
        packet = consult.build(p, self.round)
        prompt = consult.detail(p, packet["id"])["prompt"]
        for needle in ("不超过 6 小时", "没有差异", "关键对照", "必要重复", "优化排队", "估算依据"):
            self.assertIn(needle, prompt)
        self.assertNotIn("先拆小或换便宜的近似", prompt)
        for minutes in (15, 360, 361):
            text = GOOD_REPLY.replace("本轮合计约 1 小时", f"各卡合计 720 卡分钟，本轮合计 {minutes} 分钟")
            issues = consult.quality(consult.parse(text), hours=packet["round_hours"])
            if minutes <= 360:
                self.assertEqual(issues, [])
            else:
                self.assertIn("超过上限 6 小时", issues[0])
                self.assertIn("保留关键对照", issues[0])

    def test_a_handwritten_prompt_without_the_evidence_rule_is_flagged(self):
        bare = consult.detail(self.project, consult.build(self.project, self.round)["id"])["prompt"]
        for words in ("别人的结果只是参考", "只当大致参考", "未经本地验证", "依赖的外部结果", "实验个数不设上限", "总时长",
                      "合计约", "时间预算", "只作参考"):
            bare = bare.replace(words, "")
        missing = handoff.lint(bare, "plan")
        self.assertTrue(any("外部结果只作参考" in m for m in missing), missing)
        self.assertTrue(any("依赖的外部结果" in m for m in missing), missing)
        self.assertTrue(any("总时长" in m for m in missing), missing)
        for kind in ("plan", "followup", "bounce", "harvest"):
            self.assertIn("只", handoff.rules(kind))
            self.assertIn("参考", handoff.rules(kind))


class ReplyQualityTest(RelayCase):
    def test_three_digit_experiment_id_survives_but_decisions_are_not_proposals(self):
        parsed = consult.parse(GOOD_REPLY.replace("E2", "E100") + "\nD001 人类决定\n")
        self.assertEqual(set(parsed["items"]), {"D1", "E1", "E100"})
        self.assertIsNotNone(readable.ADVISOR_REF.fullmatch("C001#E100"))
        self.assertEqual(consult.quality(parsed), [])

    def test_only_elapsed_time_is_capped_and_short_rounds_pass(self):
        for duration in ("12 分钟", "半小时", "1.5 h", "两小时", "180 分钟", "2–3 小时"):
            with self.subTest(duration=duration):
                text = GOOD_REPLY.replace("本轮合计约 1 小时", "本轮合计 " + duration)
                self.assertEqual(consult.quality(consult.parse(text)), [])
        parallel = GOOD_REPLY.replace("40 分钟", "2 小时").replace("1 小时", "2 小时")
        self.assertEqual(consult.quality(consult.parse(parallel)), [])
        for duration in ("181 分钟", "3 小时 1 分钟", "2–4 小时", "3.5 h", "三个半小时", "3 小时半"):
            with self.subTest(duration=duration):
                text = GOOD_REPLY.replace("本轮合计约 1 小时", "**本轮合计**：" + duration)
                self.assertIn("超过上限 3 小时", consult.quality(consult.parse(text))[0])

    def test_explicit_parallel_total_wins_over_serial_and_gpu_subtotals(self):
        for before in ("串行合计 240 分钟", "各卡合计 4 卡时"):
            text = GOOD_REPLY.replace("本轮合计约 1 小时", before + "。\n**本轮合计**：120 分钟")
            self.assertEqual(consult.quality(consult.parse(text)), [])
        text = GOOD_REPLY.replace("本轮合计约 1 小时", "前两项合计 90 分钟。\n本轮合计 200 分钟")
        self.assertIn("超过上限", consult.quality(consult.parse(text))[0])

    def test_revisions_keep_the_pack_limit_but_need_their_own_totals_and_sources(self):
        p = self.project
        self.cli("relay", "budget", "45", "分钟")
        cid = consult.build(p, self.round)["id"]
        self.cli("relay", "budget", "3", "小时")
        self.assertIn("超过上限 45 分钟", consult.save_reply(p, cid, GOOD_REPLY)["issues"][0])
        followup = relay.baton(p, cid)
        for text in [followup["message"], followup["short"]]:
            self.assertIn("不超过 45 分钟，不设下限", text)
            self.assertNotIn("目标约", text)
        revised = GOOD_REPLY.split("### 依赖的外部结果")[0] + "### 我不确定的地方\n暂无"
        gaps = consult.save_reply(p, cid, revised)["issues"]
        for label in ("时间预算", "依赖的外部结果"):
            self.assertTrue(any(label in gap for gap in gaps))
        fits = GOOD_REPLY.replace("1 小时", "40 分钟")
        self.assertEqual(consult.save_reply(p, cid, fits)["issues"], [])
        self.review(cid, self.adopt_all_but(DISPUTE))
        letter = relay.baton(p, cid)["message"].split("## 附录")[0]
        self.assertIn("不超过 45 分钟，不设下限", letter)
        self.assertNotIn("目标约", letter)
        consult.save_reply(p, cid, GOOD_REPLY)
        final = relay.baton(p, cid)
        self.assertEqual(final["step"], 3)
        self.assertIn("超过上限 45 分钟", final["message"])
        self.assertIn("不擅自叫停", final["message"])

    def test_old_rules_dont_require_a_total(self):
        reply = re.sub(r"### 时间预算\n[^\n]+\n", "", GOOD_REPLY)
        self.assertEqual(consult.quality(consult.parse(reply), rules=2), [])
        self.assertIn("本轮合计", consult.quality(consult.parse(reply))[0])

    def test_count_is_free_but_every_item_needs_a_time_and_the_external_table(self):
        parsed = consult.parse(MANY)
        self.assertEqual(len([i for i in parsed["items"] if i.startswith("E")]), 11)
        self.assertEqual(consult.quality(parsed), [])  # eleven cheap experiments are fine
        untimed = consult.parse(GOOD_REPLY.replace("- 代价：40 分钟，单卡\n", "- 代价：单卡\n"))
        self.assertTrue(any(x.startswith("E2 的“代价”没写预计时长") for x in consult.quality(untimed)))
        no_table = consult.parse(re.sub(r"### 依赖的外部结果\n(?:\|[^\n]*\n)+\n", "", GOOD_REPLY))
        self.assertNotIn("依赖的外部结果", no_table["sections"])
        self.assertTrue(any("缺少“依赖的外部结果”" in x for x in consult.quality(no_table)))
        # Packets built under the old rules are not judged by the new ones.
        self.assertFalse([i for i in consult.quality(no_table, rules=1) if "外部" in i])
        self.assertFalse([i for i in consult.quality(untimed, rules=1) if "时长" in i])

    def test_lines_about_proposals_in_the_new_sections_are_not_new_proposals(self):
        text = GOOD_REPLY.replace("E1 约 1 小时，E2 约 40 分钟", "- E1：约 1 小时\n- E2：约 40 分钟\nE3 留到下一轮")
        parsed = consult.parse(text)
        self.assertEqual(sorted(parsed["items"]), ["D1", "E1", "E2"])
        self.assertEqual(parsed["items"]["E1"]["title"], "逐层读出对比")
        self.assertIn("E1 直接验证", parsed["sections"]["依赖的外部结果"])
        digest = handoff.plan_digest(parsed["items"], parsed["refs"], parsed["sections"])
        self.assertIn("### 依赖的外部结果", digest)
        self.assertIn("### 时间预算", digest)

    def test_an_old_packet_keeps_its_old_rules(self):
        p = self.project
        c = consult.build(p, self.round)
        pd = consult.find(p, c["id"])
        meta = read_json(pd / "consult.json")
        self.assertEqual((meta["rules"], meta["round_hours"]), (consult.RULES, "3 小时"))
        meta.pop("rules")
        write_json(pd / "consult.json", meta)
        old_style = re.sub(r"### 依赖的外部结果\n(?:\|[^\n]*\n)+\n", "", GOOD_REPLY).replace("- 代价：40 分钟，单卡\n", "")
        self.assertEqual(consult.save_reply(p, c["id"], old_style)["issues"], [])


class ReviewerRoleTest(RelayCase):
    def test_the_reviewer_checks_right_and_wrong_not_worth(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        message = relay.baton(p, c["id"])["message"]
        for needle in ("只查对错", "不判断值不值得做", "不说明结论成立", "不能当作不做的理由"):
            self.assertIn(needle, message)
        worth = dict(id="E2", stance="disagree", kind="value", advisor_view="改颜色", local_view="大概没用", question="做不做？")
        with self.assertRaisesRegex(RHError, "只查对错"):
            self.review(c["id"], self.adopt_all_but(worth))
        self.assertNotIn("value", consult.KINDS)
        self.assertEqual(consult.kind_label("value"), "对研究价值的判断不同")  # older reviews still read
        letter = self.review(c["id"], self.adopt_all_but(DISPUTE))
        self.assertTrue(letter["returned"])
        text = consult.detail(p, c["id"])["return_text"]
        for needle in ("它只管对错", "文献说法不能当裁判", "每个实验都过一遍", "审稿没提到的实验也要逐个再检查一遍",
                       "别人的结果只是参考"):
            self.assertIn(needle, text)
        self.assertEqual(handoff.lint(text, "bounce"), [])

    def test_open_questions_can_go_to_the_author_as_they_are(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        result = self.review(c["id"], self.adopt_all_but(DISPUTE), final=True)
        b = relay.baton(p, c["id"])
        self.assertEqual(b["step"], 4)
        ask = b["ask_author"]
        for needle in (result["decisions_created"][0], "颜色扰动用随机抖动，还是真实来源差异？", "随机改颜色",
                       "结果无法归因到颜色", "不必迎合任何一方", "不用重写方案", "文献结果只作参考"):
            self.assertIn(needle, ask)
        self.assertIn("拿不准时", relay.render(b))


class AfterTheRunTest(RelayCase):
    def test_the_execute_step_records_facts_and_hands_over_the_harvest(self):
        message = relay.EXECUTE % ("T002", "T002")
        for needle in ("只记事实", "生效配置", "种子", "跑前判据", "不推断原因", "不提下一步", "留给执笔方", "--results"):
            self.assertIn(needle, message)

    def test_the_story_carries_how_each_result_was_obtained(self):
        row = dict(id="EXP-001", status="succeeded", verdict="n/a", takeaway="A 比 B 高 3 个点", how="冻结模型，种子 42，逻辑回归")
        self.assertIn("（做法：冻结模型，种子 42，逻辑回归）", story._exp_line(row))
        self.assertNotIn("做法", story._exp_line(dict(row, how="")))


class HarvestTest(RelayCase):
    def setUp(self):
        super().setUp()
        mocked = patch.object(ledger, "list_exps", return_value=fixture(self.round))
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_the_author_has_room_and_reads_numbers_with_their_settings(self):
        p = self.project
        c = consult.build(p, self.line, results=True)
        prompt = consult.detail(p, c["id"])["prompt"]
        for needle in ("只是事实记录，不是结论", "每个数字连着当时的做法读", "以本轮实测为准，文献结果只作参考",
                       "尽量都列出来", "最多 %d 字" % gradients.SUMMARY_LIMIT):
            self.assertIn(needle, prompt)
        self.assertEqual(handoff.lint(prompt, "harvest"), [])
        reply = sample_reply(c)
        reply["summary"] = "长" * 2500
        reply["story"] = "意" * 2500
        reply["items"][0]["explanation"] = "细" * 1800
        saved = consult.save_reply(p, c["id"], json.dumps(reply))
        self.assertEqual(saved["status"], "imported")
        too_long = dict(reply, summary="长" * (gradients.SUMMARY_LIMIT + 1))
        c2 = consult.build(p, self.line, results=True)
        with self.assertRaisesRegex(RHError, "summary"):
            consult.save_reply(p, c2["id"], json.dumps(dict(too_long, consult=c2["id"])))

    def test_the_check_guards_against_hallucination_only(self):
        p = self.project
        c = consult.build(p, self.line, results=True)
        consult.save_reply(p, c["id"], json.dumps(sample_reply(c)))
        message = relay.baton(p, c["id"])["message"]
        for needle in ("只防幻觉", "不加你自己的解读", "把文献结果当成我们测到的", "解读和你想的不一样不算错"):
            self.assertIn(needle, message)
        self.assertIn("说法超出证据", consult.CHECK_KINDS["note"])
