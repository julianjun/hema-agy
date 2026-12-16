"""The second-pass review fixes: literature hand-off, review response, stop-and-ask, check → reply, lead dossiers."""
import contextlib
import io
import json
import os
import unittest

from lab import ask, board, lines, rounds
from lab.core import LabError, read_jsonl, read_md, read_text
from tests._util import PLAN, ProjectCase
from tests.test_ask import BRIEF, BridgeCase
from tests.test_rounds import CHECK, OBS, REPLY, RESULTS

REVIEW = """# 审稿

## 值得做的地方
- 好

## 逐卡核实
| 卡片 | 方案里的说法 | 核实 | 依据 |
|---|---|---|---|
| E1 | nnU-Net 默认 | ✓ | 原文 |

## 意见
### R1 [事实错误] 没有 test
- 依据：ls
- 建议怎么改：用 val
### R2 [建议] 存逐样本
- 依据：方便
- 建议怎么改：存 csv
### R3 [局限] 没有病人编号
- 依据：公开数据
"""


def plan_v2(rows):
    return PLAN.replace("version: 1", "version: 2") + "\n## 对审稿的回应\n| 意见 | 判断 | 理由 | Codex 的改法 | 最后怎么改 |\n|---|---|---|---|---|\n" + rows


class LiteratureTest(BridgeCase):
    def test_weak_brief_is_refused_with_reasons(self):
        self.write("research/rounds/R001/search_brief.md", "# 检索任务\n- 小目标分割\n")
        errors, _ = rounds.lint_brief(read_text(self.p.round_dir("R001") / "search_brief.md"))
        self.assertTrue(any("支撑什么决定" in e for e in errors))
        self.assertTrue(any("相邻" in e for e in errors))
        with self.assertRaises(LabError) as cm:
            ask.ask_codex(self.p, "search", "R001")
        self.assertIn("搜偏", str(cm.exception))
        self.assertEqual(self.argv_log("codex"), [])  # nothing was spent

    def test_recall_list_is_hidden_from_codex_and_checked_after(self):
        os.environ["MOCK_CODEX"] = "ok"
        self.write("research/rounds/R001/search_brief.md", BRIEF)
        rounds.set_recall(self.p, "R001", ["A", "Some Paper Nobody Found"])
        res = ask.ask_codex(self.p, "search", "R001")
        self.assertEqual(res["status"], "ok", res)
        prompt = read_text(self.p.root / res["dir"] / "prompt.md")
        self.assertNotIn("Nobody Found", prompt)
        self.assertNotIn("Nobody Found", read_text(self.p.round_dir("R001") / "search_brief.md"))
        self.assertEqual(res["recall"]["missed"], ["Some Paper Nobody Found"])
        self.assertIn("召回检查", read_text(self.p.round_dir("R001") / "search.md"))
        self.assertIn("搜到 1 篇", ask.describe(res, "Codex"))

    def test_local_search_finds_earlier_results_but_not_binned_rounds(self):
        from lab import lit
        self.write("research/rounds/R001/search.md", "| [Small Lesion Benchmark](x) | MICCAI 2024 | oral |\n")
        hits = lit.local(self.p, "small lesion")
        self.assertEqual(hits[0]["file"], "research/rounds/R001/search.md")
        rounds.trash_round(self.p, "R001", "错了")
        self.assertEqual(lit.local(self.p, "small lesion"), [])

    def test_idea_collision_check_is_saved(self):
        os.environ["MOCK_CODEX"] = "ok"
        self.write("research/ideas/I001.md", "# I001\n\n用标注密度做先验，检索相关工作\n")
        res = ask.ask_codex(self.p, "search", "I1")
        self.assertEqual(res["status"], "ok", res)
        self.assertTrue((self.p.ideas / "I001.search.md").is_file())
        with self.assertRaises(LabError):
            ask.ask_codex(self.p, "search", "I9")

    def test_review_can_search_the_web(self):
        os.environ["MOCK_CODEX"] = "ok"
        ask.ask_codex(self.p, "review", "R001")
        argv = " ".join(self.argv_log("codex")[-1])
        self.assertIn("web_search", argv)
        self.assertIn("read-only", argv)


class ReviewResponseTest(ProjectCase):
    def setUp(self):
        super().setUp()
        rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        self.write("research/rounds/R001/review.md", REVIEW)

    def test_every_objection_needs_an_answer(self):
        self.assertEqual(rounds.stage(self.p, "R001")["code"], "respond")
        self.write("research/rounds/R001/plan.md", plan_v2("| R1 没有 test | 我错了 | 记错了 | 采纳 | 用 val |\n"))
        warns = rounds.lint_plan(self.p, "R001")["warnings"]
        self.assertTrue(any("漏了 R2" in w for w in warns), warns)
        self.assertFalse(any("R3" in w for w in warns))  # plain limitations need no answer

    def test_giving_in_on_everything_is_flagged(self):
        self.write("research/rounds/R001/plan.md", plan_v2(
            "| R1 没有 test | 我错了 | 记错了 | 采纳 | 用 val |\n| R2 存逐样本 | 我错了 | 对 | 采纳 | 存 |\n"))
        warns = rounds.lint_plan(self.p, "R001")["warnings"]
        self.assertTrue(any("全部认错" in w for w in warns), warns)
        self.write("research/rounds/R001/plan.md", plan_v2(
            "| R1 没有 test | 我错了 | 记错了 | 采纳 | 用 val |\n"
            "| R2 存逐样本 | 对方说得对，但我的点仍成立 | 理由里提到挑刺二字也没关系 | 改良后采纳 | 只存 E1 |\n"))
        warns = rounds.lint_plan(self.p, "R001")["warnings"]
        self.assertFalse(any("全部" in w for w in warns), warns)
        self.assertEqual(rounds.stage(self.p, "R001")["code"], "approve")

    def test_review_without_fact_table_is_sent_back(self):
        msgs = rounds.lint_review(self.p, REVIEW.replace("## 逐卡核实", "## 别的"))
        self.assertTrue(any("逐卡核实" in m for m in msgs))


class StopAndAskTest(ProjectCase):
    def test_answer_in_dashboard_then_codex_continues(self):
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        rounds.decide(p, rid, {"E1": ("approved", ""), "E2": ("approved", "")}, via="test")
        stopped = RESULTS.replace("- **状态**：完成\n- **主要数字**：50 张",
                                  "- **状态**：停下问你\n- **问你**：数据集A 只有 30 张小目标图，要换成 B 吗？\n- **主要数字**：50 张")
        self.write("research/rounds/R001/results.md", stopped)
        st = rounds.stage(p, rid)
        self.assertEqual((st["who"], st["code"]), ("you", "answer"))
        with self.assertRaises(LabError):
            rounds.answer(p, rid, "E1", "随便", via="test")  # E1 is not asking anything
        rounds.answer(p, rid, "E2", "不换，用这 30 张，局限里写一句", via="test")
        st = rounds.stage(p, rid)
        self.assertEqual((st["who"], st["code"]), ("codex", "run"))
        self.assertIn("回答了 E2", st["say"])
        # a new question on the same experiment needs a new answer
        self.write("research/rounds/R001/results.md", stopped.replace("要换成 B 吗", "要不要只测不训"))
        self.assertEqual(rounds.stage(p, rid)["code"], "answer")

    def test_answer_is_human_only(self):
        from lab.cli import main
        rounds.new_round(self.p, "试试")
        os.environ["LAB_AGENT"] = "codex"
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["answer", "R1", "E2", "换", "-y"]), 2)


class ConfusedTest(ProjectCase):
    def test_explained_card_goes_back_to_the_researcher(self):
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        rounds.decide(p, rid, {"E1": ("confused", "分组是什么意思"), "E2": ("dropped", "")}, via="test")
        self.assertEqual(rounds.stage(p, rid)["code"], "explain")
        self.write("research/rounds/R001/explain.md", "# 讲解\n\n## 讲解 E1\n按面积分三组。\n")
        os.utime(self.p.round_dir(rid) / "explain.md", None)
        st = rounds.stage(p, rid)
        self.assertEqual((st["who"], st["code"]), ("you", "approve"), st)


class CheckReplyTest(ProjectCase):
    def setUp(self):
        super().setUp()
        rid = rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        rounds.decide(self.p, rid, {"E1": ("approved", ""), "E2": ("approved", "")}, via="test")
        self.write("research/rounds/R001/results.md", RESULTS)
        self.write("research/rounds/R001/observations.md", OBS)

    def test_question_mark_needs_a_reason(self):
        obs = rounds.parse_observations(OBS)
        bad = CHECK.replace("- **数字**：✗ 是 15 张，不是 17 张", "- **数字**：?")
        msgs = rounds.lint_check(obs, rounds.parse_check(bad))
        self.assertTrue(any("O2" in m and "为什么查不了" in m for m in msgs), msgs)
        ok = CHECK.replace("- **数字**：✗ 是 15 张，不是 17 张", "- **数字**：? 原始输出里没有逐图的边缘标记，要 crops.csv 才能核")
        self.assertFalse(any("为什么查不了" in m for m in rounds.lint_check(obs, rounds.parse_check(ok))))

    def test_reply_stage_and_balance(self):
        self.write("research/rounds/R001/check.md", CHECK)
        self.assertEqual(rounds.stage(self.p, "R001")["code"], "reply")
        obs, checks = rounds.parse_observations(OBS), rounds.parse_check(CHECK)
        caved = REPLY.replace("- **判断**：无异议", "- **判断**：我错了")
        # O2's numbers really were wrong, so conceding it is fine; O1 was only questioned → caving there is flagged
        self.assertFalse(rounds.lint_reply(obs, checks, rounds.parse_reply(caved)))
        checks["O1"]["mark"] = "✓"
        checks2 = dict(checks)
        checks2["O2"] = dict(checks["O2"], mark="?")
        msgs = rounds.lint_reply(obs, checks2, rounds.parse_reply(caved))
        self.assertTrue(any("全部认错" in m for m in msgs), msgs)
        self.write("research/rounds/R001/reply.md", REPLY)
        self.assertEqual(rounds.stage(self.p, "R001")["code"], "curate")
        detail = board.round_detail(self.p, "R001")
        self.assertEqual(detail["reply"]["items"]["O2"]["kind"], "wrong")
        self.assertIn("15/21", detail["reply"]["items"]["O2"]["now"])

    def test_headless_reply_job(self):
        from tests.test_ask import MOCKS
        os.environ["LAB_GEMINI_BIN"] = os.path.join(MOCKS, "agy")
        os.environ["MOCK_AGY"] = "ok"
        self.write("research/rounds/R001/check.md", CHECK)
        res = ask.ask_gemini(self.p, "reply", "R001")
        self.assertEqual(res["status"], "ok", res)
        self.assertEqual(read_md(self.p.round_dir("R001") / "reply.md")[0]["author"], "gemini")

    def test_trashing_an_experiment_also_moves_the_reply(self):
        self.write("research/rounds/R001/check.md", CHECK)
        self.write("research/rounds/R001/reply.md", REPLY)
        rounds.trash_exp(self.p, "R001", "E2", "抽样错了")
        self.assertNotIn("15/21", read_text(self.p.round_dir("R001") / "reply.md"))
        self.assertIn("回收站", read_text(self.p.round_dir("R001") / "reply.md"))


class LeadDossierTest(ProjectCase):
    def setUp(self):
        super().setUp()
        rid = rounds.new_round(self.p, "我想看看小目标是不是特别差")
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        rounds.decide(self.p, rid, {"E1": ("approved", ""), "E2": ("approved", "")}, via="test")
        self.write("research/rounds/R001/results.md", RESULTS)
        self.write("research/rounds/R001/observations.md", OBS)
        self.write("research/rounds/R001/check.md", CHECK)
        self.write("research/rounds/R001/reply.md", REPLY)

    def test_kept_lead_carries_its_story(self):
        row = lines.keep(self.p, "R001", "O1", "star", "可能是标注问题", via="test")
        text = read_text(self.p.leads / ("%s.md" % row["id"]))
        for must in ("可能是标注问题", "小目标 Dice 0.41", "数字**：✓", "数字都对上了",
                     "按面积三等分算 Dice", "官方 train 训练", "小 0.41", "我想看看小目标", "只作参考"):
            self.assertIn(must, text)
        md = read_text(self.p.lines_md)
        self.assertIn("leads/%s.md" % row["id"], md)
        self.assertIn("可能部分来自漏标", md)  # Gemini's wording after the check
        lines.keep(self.p, "R001", "O1", "drop", via="test")
        self.assertFalse((self.p.leads / ("%s.md" % row["id"])).exists())

    def test_binned_round_loses_dossiers_and_dig_deeper(self):
        row = lines.keep(self.p, "R001", "O1", "star", via="test")
        rid2 = rounds.new_round(self.p, "沿这条看看是不是漏标", from_lead=row["id"])
        meta, body = read_md(self.p.round_dir(rid2) / "ask.md")
        self.assertEqual(meta["from"], row["id"])
        self.assertIn("research/leads/%s.md" % row["id"], body)
        self.assertIn(row["id"], rounds.stage(self.p, rid2)["say"])
        rounds.trash_round(self.p, "R001", "方向错了")
        self.assertFalse((self.p.leads / ("%s.md" % row["id"])).exists())
        with self.assertRaises(LabError):
            rounds.new_round(self.p, "再挖", from_lead=row["id"])


class AgyHardeningTest(BridgeCase):
    def test_print_timeout_cut_is_not_success(self):
        os.environ["MOCK_AGY"] = "cut"
        res = ask.ask_gemini(self.p, "observe", "R001")
        self.assertEqual(res["status"], "timeout")
        self.assertFalse((self.p.round_dir("R001") / "observations.md").exists())
        argv = self.argv_log("agy")[-1]
        self.assertIn("--print-timeout", argv)

    def test_display_model_names(self):
        names = ask.parse_model_list("Available models:\n  * Gemini 3.5 Neon (High)   [default]\n"
                                     "  - Gemini 3.5 Neon (Medium)\n  - Gemini 3.5 Carbon (High)\n")
        self.assertEqual(names, ["Gemini 3.5 Neon (High)", "Gemini 3.5 Neon (Medium)", "Gemini 3.5 Carbon (High)"])
        self.assertEqual(ask.pick(["*neon*high*", "*neon*"], names), "Gemini 3.5 Neon (High)")
        self.assertEqual(ask.pick(["*neon*medium*", "*neon*"], names), "Gemini 3.5 Neon (Medium)")


class OverviewTest(ProjectCase):
    def test_old_gemini_failure_disappears_after_a_success(self):
        from lab import ask as ask_mod
        ask_mod._log(self.p, {"cli": "gemini", "status": "failed", "error": "quota", "by": "researcher"})
        self.assertEqual(len(board.overview(self.p)["gemini_problems"]), 1)
        ask_mod._log(self.p, {"cli": "gemini", "status": "ok", "by": "researcher"})
        self.assertEqual(board.overview(self.p)["gemini_problems"], [])


if __name__ == "__main__":
    unittest.main()
