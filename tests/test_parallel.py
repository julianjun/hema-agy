"""Offline acceptance scenarios. No remote assistant or training command."""
import contextlib
import io
import os
from unittest.mock import patch

from lab import ask, board, rounds, runs
from lab.cli import main
from lab.core import LabError, read_json, read_text, write_json
from tests._util import PLAN, ProjectCase
from tests.test_ask import BridgeCase
from tests.test_flow_v2 import REVIEW, plan_v2
from tests.test_rounds import OBS, RESULTS, CHECK, REPLY


class IndependentWork(ProjectCase):
    def setUp(self):
        super().setUp()
        self.r = rounds.new_round(self.p, "原始问题")
        self.d = self.p.round_dir(self.r)
        self.save("plan", PLAN.replace("version: 1", "version: 2"))

    def save(self, name, text):
        self.write("research/rounds/R001/" + name + ".md", text)

    def decide(self, **states):
        rounds.decide(self.p, self.r, {k: (v, "") for k, v in states.items()}, "test")

    def actions(self):
        detail = board.round_detail(self.p, self.r)
        overview = board.overview(self.p)
        self.assertEqual([a["label"] for a in detail["actions"] if a["who"] != "done"],
                         [a["label"] for a in overview["turn"]])
        return {a["code"]: a["ids"] for a in detail["actions"]}

    def test_review_judgment_is_independent_and_only_affects_relevant_card(self):
        self.save("review", REVIEW.replace("没有 test", "E2 没有 test"))
        self.save("plan", plan_v2("| R1 | 我错了 | | | |\n| R2 | 挑刺 | 文件已有 | 不采纳 | 保留 |"))
        self.assertIn("respond", self.actions())
        self.decide(E1="approved")
        self.assertEqual(self.actions()["run"], ["E1"])
        with self.assertRaises(LabError):
            self.decide(E2="approved")
        self.save("plan", plan_v2("| R1 | 我的点仍成立 | 只改名称 | 部分采纳 | 沿用原划分 |\n"
                                   "| R2 | 挑刺 | 文件已有 | 不采纳 | 保留 |"))
        self.decide(E2="approved")
        self.assertEqual(self.actions(), {"run": ["E1", "E2"]})

    def test_pause_does_not_block_independent_experiments(self):
        self.decide(E1="approved", E2="approved")
        self.save("results", "## E1 · 对照\n- **状态**：停下问你\n- **问你**：保留原划分吗？")
        self.assertEqual(self.actions(), {"run": ["E2"], "answer": ["E1"]})
        with self.assertRaises(LabError):
            runs.preflight(self.p, self.r, "E1")
        runs.preflight(self.p, self.r, "E2")
        rounds.answer(self.p, self.r, "E1", "保留", "test")
        with patch("lab.runs.supervise") as runner:
            with self.assertRaises(LabError):
                runs.start(self.p, self.r, "E1", ["fixture"])
            runner.assert_not_called()
            runner.side_effect = lambda rd, echo: read_json(rd / "meta.json")
            r = runs.start(self.p, self.r, "E1", ["fixture"], note="沿用官方划分")
            self.assertEqual(r["meta"]["decision"]["answer"], "保留")
        self.save("results", RESULTS)
        self.assertIn("E1", board.round_detail(self.p, self.r)["reminders"])
        self.assertIn("observe", self.actions())

    def test_clarification_is_per_card(self):
        self.decide(E1="approved", E2="confused")
        self.assertEqual(self.actions(), {"run": ["E1"], "explain": ["E2"]})
        self.save("explain", "## 讲解 E1\n只解释第一项")
        self.assertIn("explain", self.actions())
        self.save("explain", "## 讲解 E2\n只解释第二项")
        self.assertEqual(self.actions(), {"run": ["E1"], "approve": ["E2"]})
        self.decide(E1="hold")
        self.assertEqual(self.actions(), {"approve": ["E2"]})

    def test_late_and_revised_results_even_when_nothing_found(self):
        self.decide(E1="approved", E2="approved")
        self.save("results", RESULTS.split("## E2")[0])
        self.assertEqual(self.actions(), {"run": ["E2"], "observe": ["E1"]})
        tag = next(x for x in rounds.facts(self.p, self.r).splitlines() if x.startswith("seen:"))
        self.save("observations", "---\n" + tag + "\n---\n## 这轮没发现反常\n看过分组")
        self.assertEqual(self.actions(), {"run": ["E2"]})
        self.save("results", RESULTS)
        self.assertEqual(self.actions(), {"observe": ["E2"]})
        self.save("results", RESULTS.replace("0.41", "0.42"))
        self.assertEqual(self.actions(), {"observe": ["E1", "E2"]})

    def test_old_dashboard_does_not_approve_new_content(self):
        displayed = board.round_detail(self.p, self.r)["displayed"]
        self.save("plan", PLAN.replace("三等分", "四等分"))
        with self.assertRaises(LabError):
            rounds.decide(self.p, self.r, {"E1": ("approved", "")}, via="test", displayed=displayed)
        self.assertEqual(rounds.approved(self.p, self.r), [])

    def test_card_revision_is_preserved(self):
        self.decide(E1="approved")
        self.save("plan", PLAN.replace("version: 1", "version: 2").replace("三等分", "四等分"))
        self.assertEqual(rounds.approved(self.p, self.r), [])
        self.decide(E1="approved")
        change = rounds.load_approval(self.p, self.r)["history"][-2]
        self.assertIn("三等分", change["before"])
        self.assertIn("四等分", change["after"])

    def test_in_progress_never_looks_like_another_launch(self):
        self.decide(E1="approved", E2="approved")
        write_json(self.p.runs / self.r / "E1" / "demo" / "meta.json",
                   {"round": self.r, "exp": "E1", "status": "running", "pid": os.getpid()})
        self.assertEqual(self.actions(), {"running": ["E1"], "run": ["E2"]})
        with self.assertRaises(LabError):
            runs.preflight(self.p, self.r, "E1")

    def test_unknown_reason_is_allowed_and_incomplete_check_only_affects_one_observation(self):
        self.save("observations", OBS)
        self.save("check", CHECK.replace("说法**：可以", "说法**：? 这次比较不能分清原因", 1)
                  .replace("✗ 是 15 张，不是 17 张", "?"))
        self.assertEqual(self.actions()["reply"], ["O1"])
        self.assertEqual(self.actions()["check"], ["O2"])
        self.save("reply", REPLY.split("## O2")[0])
        self.assertEqual(self.actions()["curate"], ["O1"])
        self.assertEqual(self.actions()["check"], ["O2"])


class BridgeAcceptance(BridgeCase):
    def test_facts_exclude_opinions_and_unapproved_results(self):
        self.write("research/rounds/R001/plan.md", PLAN + "\n## 对审稿的回应\nBIAS\n")
        self.write("research/rounds/R001/check.md", "BIAS")
        self.write("research/rounds/R001/results.md", RESULTS.replace("## E2", "- **建议**：BIAS\n## E2"))
        rounds.decide(self.p, "R001", {"E2": ("hold", "")}, "test")
        r = ask.ask_gemini(self.p, "observe", "R001")
        prompt = read_text(self.p.root / r["dir"] / "prompt.md")
        self.assertIn("0.41", prompt)
        self.assertNotIn("BIAS", prompt)
        self.assertNotIn("50 张里", prompt)
        with self.assertRaises(LabError):
            ask.ask_gemini(self.p, "observe", "R001")

    def test_bad_check_is_not_published_and_can_be_repaired_incrementally(self):
        self.write("research/rounds/R001/observations.md", OBS)
        broken = CHECK.replace("✗ 是 15 张，不是 17 张", "?")
        def result(answer):
            return dict(status="ok", model="fixture", effort="high", sec=1, answer=answer, thread="1")
        with patch("lab.ask.run_codex", side_effect=[result(broken), result(broken), result(CHECK[CHECK.index("## O2"):])]):
            first = ask.ask_codex(self.p, "check", "R001")
            self.assertEqual(first["status"], "incomplete")
            path = self.p.round_dir("R001") / "check.md"
            self.assertEqual(list(rounds.parse_check(read_text(path))), ["O1"])
            self.assertEqual(ask.ask_codex(self.p, "check", "R001")["status"], "ok")
            self.assertEqual(list(rounds.parse_check(read_text(path))), ["O1", "O2"])

    def test_promotion_survives_incremental_merge_and_uses_new_number(self):
        d = self.p.round_dir("R001")
        self.write("research/rounds/R001/observations.md", OBS)
        review = CHECK + "\n## 可能漏掉的线索\n### M1 · 分组差异\n分组数据"
        merged = ask._merge_sections("# 核对", review, ["O1", "O2"])
        self.assertEqual(rounds.candidate_ids(merged), ["M1"])
        self.write("research/rounds/R001/check.md", merged)
        self.assertIn("M1", rounds.observation_states(d))
        answer = REPLY + """
## O3 · 分组差异
- **判断**：无异议
- **回应**：采纳 M1
- **现在的说法**：反向变化
- **涉及**：E1
### 最终完整表述
按来源分组后，两个方向的变化不同，需进一步验证。
## 对 Codex 补充候选的取舍
| 候选 | 取舍 | 理由 |
|---|---|---|
| M1 | 采纳升格 O3 | 分组后方向不同 |
"""
        response = dict(status="ok", model="fixture", reported_model="fixture", effort="medium", sec=1, answer=answer)
        with patch("lab.ask.run_gemini", return_value=response):
            res = ask.ask_gemini(self.p, "reply", "R001")
        self.assertEqual(res["status"], "ok", res)
        self.assertIn("采纳升格 O3", read_text(d / "reply.md"))
        self.assertIn("先看 O1", read_text(d / "reply.md"))
        states = rounds.observation_states(d)
        self.assertEqual(states["O3"]["code"], "curate")
        self.assertNotIn("M1", states)
        self.assertIn("O4", rounds.facts(self.p, "R001"))
        self.assertIn("O3", [o["id"] for o in board.overview(self.p)["recent"]])

    def test_short_reply_and_missing_evidence_are_flagged(self):
        from lab.media import evidence_errors
        from tests.test_rounds import OLD_REPLY
        d = self.p.round_dir("R001")
        for name, body in (("observations", OBS), ("check", CHECK), ("reply", OLD_REPLY)):
            self.write("research/rounds/R001/" + name + ".md", body)
        self.assertEqual(rounds.observation_states(d)["O1"]["code"], "reply")
        self.write("research/rounds/R001/results.md", """## E1 · 分组
- **状态**：完成
### 核心结果
**表 1-1　结果**
|组|分|
|---|---|
|甲|1|
### 精选图表与实拍样例
- [图](charts/no.pdf#page=2) — 对照
""")
        self.write("research/rounds/R001/reply.md", REPLY.replace("小目标 Dice", "[缺表](results.md#table-1-2) 小目标 Dice"))
        self.assertIn("关键证据图", str(rounds.observation_states(d)["O1"]["gaps"]))
        errors = str(evidence_errors(self.p, "R001"))
        self.assertIn("charts/no.pdf#page=2", errors)
        self.assertIn("1-2", errors)

    def test_model_choices_are_separate_and_exact(self):
        catalog = ask.parse_model_list("gemini-4-neon-xhigh\tNeon (XHigh)\ngemini-4-neon-high\tNeon (High)\n"
                                       "gemini-4-neon-medium\tNeon (Medium)\nclaude-opus-5-5-medium\tOpus\n"
                                       "gemini-pro-orchestrator\tOrchestrator (Carbon)")
        with patch("lab.ask.agy_models", return_value=catalog):
            self.assertEqual(ask.interactive_argv(self.p, "claude")[1:], ["--model", "claude-opus-5-5-medium", "--effort", "medium"])
            self.assertEqual(ask.interactive_argv(self.p, "gemini", True)[2], "gemini-4-neon-high")
            self.assertEqual(ask.interactive_argv(self.p, "gemini")[2], "gemini-4-neon-medium")
            with self.assertRaises(LabError):
                ask.interactive_argv(self.p, "claude", True)
            os.environ["LAB_GEMINI_MODEL"] = "gemini-pro-orchestrator"
            with self.assertRaises(LabError):
                ask.resolve(self.p, "gemini")
        with patch("lab.ask.agy_models", return_value=catalog[:3]), self.assertRaises(LabError):
            ask.interactive_argv(self.p, "claude")

    def test_no_surprise_covers_only_material_sent_and_preserves_previous_text(self):
        self.write("research/rounds/R001/observations.md", OBS.split("## O2")[0].replace("E1、E2", "E1"))
        answer = dict(status="ok", model="fixture", effort="medium", sec=1,
                      answer="## 这轮没发现反常\n已核对新增分组")
        with patch("lab.ask.run_gemini", return_value=answer):
            ask.ask_gemini(self.p, "observe", "R001")
        text = read_text(self.p.round_dir("R001") / "observations.md")
        self.assertIn("小目标比预期差得多", text)
        self.assertIn("已核对新增分组", text)
        self.assertNotIn("observe", [a["code"] for a in rounds.stages(self.p, "R001")])

    def test_timeout_counts_and_no_spontaneous_model_call(self):
        os.environ["LAB_AGENT"] = "codex"
        with contextlib.redirect_stderr(io.StringIO()):
            for args in (["open", "claude"], ["ask", "gemini", "observe", "R1"], ["doctor", "--live"]):
                self.assertEqual(main(args), 2)
        self.assertEqual(self.argv_log("agy"), [])
        for _ in range(2):
            ask._log(self.p, {"cli": "gemini", "by": "assistant", "round": "R001", "status": "timeout"})
        with self.assertRaises(LabError):
            ask.ask_gemini(self.p, "observe", "R001")
