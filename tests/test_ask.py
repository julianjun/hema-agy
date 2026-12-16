import json
import os
import unittest

from lab import ask, rounds
from lab.core import LabError, read_jsonl, read_md, read_text, write_json
from tests._util import PLAN, ProjectCase
from tests.test_rounds import RESULTS

BRIEF = """# R001 检索任务
## 这次检索要支撑什么决定
E1 按什么分组、和谁比
## 要回答的问题
- Q1 同行怎么按目标大小分组报告分割结果？（深度：要实验设置）
## 我已经知道的
- nnU-Net（读过原文）
## 方向
- 本领域：small lesion segmentation
- 相邻领域：small object detection（自然图像）
- 别的领域：class imbalance / long tail in statistics
"""

MOCKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mocks")


class BridgeCase(ProjectCase):
    def setUp(self):
        super().setUp()
        os.environ["LAB_GEMINI_BIN"] = os.path.join(MOCKS, "agy")
        os.environ["LAB_CODEX_BIN"] = os.path.join(MOCKS, "codex")
        os.environ["LAB_CODEX_MODEL"] = "gpt-astra"
        os.environ["LAB_CODEX_SEARCH_MODEL"] = "gpt-sol"
        os.environ["MOCK_LOG"] = str(self.root / ".lab" / "mock.jsonl")
        rounds.new_round(self.p, "我想看看小目标是不是特别差")
        self.write("research/rounds/R001/plan.md", PLAN)
        rounds.decide(self.p, "R001", {"E1": ("approved", ""), "E2": ("approved", "")}, via="test")
        self.write("research/rounds/R001/results.md", RESULTS)

    def argv_log(self, binary):
        return [r["argv"] for r in read_jsonl(self.root / ".lab" / "mock.jsonl") if r["bin"] == binary]


class GeminiTest(BridgeCase):
    def test_model_resolution_prefers_newest_neon_and_never_carbon(self):
        m = ask.resolve(self.p, "gemini", "default")
        self.assertEqual(m["model"], "gemini-3.1-neon-medium")
        self.assertEqual(ask.resolve(self.p, "gemini", "plan")["model"], "gemini-3-neon-high")
        os.environ["LAB_GEMINI_MODEL"] = "gemini-3-carbon"
        with self.assertRaises(LabError):
            ask.resolve(self.p, "gemini", "default")
        os.environ.pop("LAB_GEMINI_MODEL")
        write_json(self.p.config, {"gemini": {"default": {"models": ["*carbon*"]}}})
        with self.assertRaises(LabError):
            ask.resolve(self.p, "gemini", "default")

    def test_observe_ok_writes_in_geminis_name(self):
        os.environ["MOCK_AGY"] = "ok"
        self.write("research/rounds/R001/check.md", "# 核对\n\n## O9\n- **数字**：✗ CODEX-OPINION-MARKER\n")
        res = ask.ask_gemini(self.p, "observe", "R001")
        self.assertEqual(res["status"], "ok", res)
        meta, body = read_md(self.p.round_dir("R001") / "observations.md")
        self.assertEqual(meta["author"], "gemini")
        self.assertIn("小目标特别差", body)
        argv = self.argv_log("agy")[-1]
        self.assertIn("-p", argv)
        self.assertNotIn("carbon", " ".join(argv))
        prompt = argv[argv.index("-p") + 1]
        self.assertIn("0.41", prompt)               # results are inlined
        self.assertNotIn("CODEX-OPINION-MARKER", prompt)  # Codex's opinions are not shown

    def test_headless_denial_is_partial_not_success(self):
        os.environ["MOCK_AGY"] = "deny"
        res = ask.ask_gemini(self.p, "observe", "R001")
        self.assertEqual(res["status"], "partial")
        self.assertTrue(res["denials"])
        self.assertFalse((self.p.round_dir("R001") / "observations.md").exists())
        self.assertIn("动作被拒绝", ask.describe(res, "Gemini"))

    def test_empty_output_is_failure_and_nothing_written(self):
        os.environ["MOCK_AGY"] = "empty"
        res = ask.ask_gemini(self.p, "observe", "R001")
        self.assertEqual(res["status"], "failed")
        self.assertFalse((self.p.round_dir("R001") / "observations.md").exists())
        self.assertIn("不能让 Codex 代写", ask.describe(res, "Gemini"))

    def test_quota_is_reported_plainly(self):
        os.environ["MOCK_AGY"] = "quota"
        res = ask.ask_gemini(self.p, "observe", "R001")
        self.assertEqual(res["status"], "failed")
        self.assertIn("额度", res["error"])

    def test_reported_carbon_voids_the_answer(self):
        os.environ["MOCK_AGY"] = "carbon"
        res = ask.ask_gemini(self.p, "observe", "R001")
        self.assertEqual(res["status"], "failed")
        self.assertIn("Carbon", res["error"])
        self.assertFalse((self.p.round_dir("R001") / "observations.md").exists())

    def test_stream_transport_when_supported(self):
        os.environ["MOCK_AGY"] = "stream"
        res = ask.ask_gemini(self.p, "ask", "R001", question="小目标为什么难？")
        self.assertEqual(res["status"], "ok", res)
        self.assertEqual(res["transport"], "stream-json")
        write_json(self.p.config, {"gemini": {"transport": "print-json"}})
        os.environ["MOCK_AGY"] = "ok"
        self.assertEqual(ask.ask_gemini(self.p, "ask", "R001", question="再问")["transport"], "print-json")

    def test_assistant_calls_are_capped_per_round(self):
        os.environ["MOCK_AGY"] = "ok"
        os.environ["LAB_AGENT"] = "codex"
        ask.ask_gemini(self.p, "ask", "R001", question="一")
        ask.ask_gemini(self.p, "ask", "R001", question="二")
        with self.assertRaises(LabError):
            ask.ask_gemini(self.p, "ask", "R001", question="三")
        os.environ.pop("LAB_AGENT")
        self.assertEqual(ask.ask_gemini(self.p, "ask", "R001", question="研究员自己问")["status"], "ok")

    def test_plan_is_not_a_headless_job(self):
        with self.assertRaises(LabError):
            ask.ask_gemini(self.p, "plan", "R001")


class CodexTest(BridgeCase):
    def test_review_writes_review_and_snapshots_v1(self):
        os.environ["MOCK_CODEX"] = "ok"
        res = ask.ask_codex(self.p, "review", "R001")
        self.assertEqual(res["status"], "ok", res)
        d = self.p.round_dir("R001")
        self.assertTrue((d / "plan.v1.md").is_file())
        meta, body = read_md(d / "review.md")
        self.assertEqual(meta["author"], "codex")
        self.assertIn("[事实错误]", body)
        argv = self.argv_log("codex")[-1]
        self.assertIn("read-only", argv)
        self.assertIn("gpt-astra", argv)
        self.assertEqual(rounds.stage(self.p, "R001")["code"], "respond")

    def test_badly_formatted_review_gets_one_fix_in_same_thread(self):
        os.environ["MOCK_CODEX"] = "badreview"
        res = ask.ask_codex(self.p, "review", "R001")
        self.assertEqual(res["lint"], [])
        calls = self.argv_log("codex")
        self.assertEqual(len(calls), 2)
        self.assertIn("resume", calls[1])
        self.assertIn("th-1", calls[1])

    def test_no_third_review(self):
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        with self.assertRaises(LabError):
            ask.ask_codex(self.p, "review", "R001")

    def test_search_uses_search_model_and_network(self):
        os.environ["MOCK_CODEX"] = "ok"
        self.write("research/rounds/R001/search_brief.md", BRIEF)
        res = ask.ask_codex(self.p, "search", "R001")
        self.assertEqual(res["status"], "ok")
        argv = self.argv_log("codex")[-1]
        self.assertIn("gpt-sol", argv)
        self.assertIn("workspace-write", argv)
        self.assertTrue((self.p.round_dir("R001") / "search.md").is_file())

    def test_failure_writes_nothing(self):
        os.environ["MOCK_CODEX"] = "fail"
        res = ask.ask_codex(self.p, "review", "R001")
        self.assertEqual(res["status"], "failed")
        self.assertIn("usage limit", res["error"])
        self.assertFalse((self.p.round_dir("R001") / "review.md").exists())
        log = read_jsonl(self.p.local / "calls.jsonl")
        self.assertEqual(log[-1]["status"], "failed")

    def test_codex_agent_env_is_marked(self):
        # The bridge marks the child process so that `lab approve` etc. refuse it.
        os.environ["MOCK_CODEX"] = "ok"
        ask.ask_codex(self.p, "ask", question="数据集A 有多少张图？")
        rec = read_jsonl(self.p.local / "calls.jsonl")[-1]
        self.assertEqual(rec["by"], "researcher")


if __name__ == "__main__":
    unittest.main()
