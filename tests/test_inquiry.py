import contextlib
import io
import json
from unittest import mock

from rh import cli, inquiry, ledger, notes, records, status, timeline, workspace
from rh.dashboard.server import Views
from rh.util import RHError
from tests._util import ProjectCase
from tests.test_skills import SKILLS, load_script


class InquiryTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.n = notes.add(self.project, "短片段也能预测吗？", "question")["id"]
        self.args = ["why", "new", "--title", "为什么短片段也有效", "--from", self.n, "--expected", "需要上下文",
                     "--observed", "待测，来自研究者疑问", "--explain", "局部足够", "--rival", "背景捷径",
                     "--test", "只替换背景，若不变支持前者", "--cost", "CPU 5 分钟", "--route", "curiosity"]

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(0, cli.main(list(args)))
            return buf.getvalue()

    def test_cycle_and_revision(self):
        self.run_cli(*self.args)
        self.run_cli("hyp", "new", "--title", "局部信息足够", "--motivated-by", "Q001")
        e = ledger.new(self.project, "替换背景", "probe", "固定主体变换背景后，验证表现是否不变", command="true", hypothesis="H001")
        ledger.run(self.project, e["id"])
        self.run_cli("exp", "close", e["id"], "--verdict", "inconclusive", "--conclusion", "缺失匹配对照，暂时无法判断")
        self.run_cli("exp", "close", e["id"], "--verdict", "refutes", "--observed", "排序反转",
                     "--attribution", "仍可能是压缩伪影", "--next", "分层复核", "--conclusion", "不符合原有不变性预测")
        self.run_cli("why", "set", "Q001", "--status", "answered", "--field", "answer=EXP-001 只否定原预测")
        child = self.args.copy()
        child[5] = e["id"]
        self.run_cli(*child, "--parent", "Q001")
        self.run_cli("idea", "new", "--title", "重审协议", "--grounded-by", "H001")
        self.run_cli("idea", "set", "I001", "--field", "mechanism=匹配", "--log", "证据有限，暂缓")
        nodes = json.loads(self.run_cli("why", "tree", "--json"))
        self.assertEqual(nodes, inquiry.threads(self.project))
        self.assertEqual(nodes[0]["children"], ["Q002"])
        self.assertEqual(nodes[0]["ideas"], ["I001"])
        self.assertEqual(nodes[0]["hypotheses"][0]["experiments"][0]["conclusion"]["observed"], "排序反转")
        story = timeline.exp_story(self.project, e["id"])
        self.assertEqual(story["history"][0]["verdict"], "inconclusive")
        self.assertIn("暂缓", str(timeline.events(self.project)))
        self.assertIn("Q002", self.run_cli("why", "tree"))
        self.assertEqual({x["id"] for x in status.trail(self.project, "Q002")["nodes"]},
                         {self.n, "Q001", "Q002", "EXP-001", "H001"})
        self.assertFalse([i for i in workspace.check(self.project) if "不存在" in i["msg"]])
        self.assertEqual(Views(self.project).summary(requested_advice=True)["advice"][0]["ref"], "Q002")

    def test_probe_evidence_visible_from_hypothesis_and_idea(self):
        self.run_cli(*self.args)
        self.run_cli("hyp", "new", "--title", "背景捷径", "--motivated-by", "Q001")
        self.run_cli("idea", "new", "--title", "重新加权", "--grounded-by", "H001")
        ledger.new(self.project, "核对", "probe", "检验在移除背景后预测是否稳定", command="true", hypothesis="H001")
        for start in ("I001", "H001", "EXP-001"):
            graph = status.trail(self.project, start)
            self.assertTrue({"H001", "EXP-001", "Q001"}.issubset(n["id"] for n in graph["nodes"]))
            self.assertEqual(1, sum({e["from"], e["to"]} == {"H001", "EXP-001"} for e in graph["edges"]))
        self.assertEqual([], status.trail(self.project, "I001", 0)["edges"])

    def test_handoff_requires_current_scope(self):
        task = records.create(self.project, "task", "测试委托", {"owner": "codex_coder", "write_scope": ["src/"]})[0]
        self.approve(task)
        with mock.patch("subprocess.Popen", side_effect=AssertionError("unexpected dispatch")):
            self.assertIn("src/", inquiry.handoff(self.project, "codex", "实现", [self.n], task))
            records.update(self.project, task, fields={"write_scope": ["src/", "configs/"]})
            with self.assertRaises(RHError):
                inquiry.handoff(self.project, "codex", "实现", [self.n], task)

    def test_no_dispatch_or_changes(self):
        self.run_cli(*self.args)
        self.run_cli("decide", "new", "--title", "选哪条", "--related", "Q001", "--option", "先停")
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        with mock.patch("subprocess.Popen", side_effect=AssertionError("unexpected subprocess")):
            self.assertIn("D001", self.run_cli("next"))
            self.assertIn("只读", self.run_cli("handoff", "agy", "--goal", "提出反例", "--about", "Q001"))
        self.assertEqual(before, {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()})
        self.assertEqual(inquiry.threads(self.project)[0]["decisions"][0]["id"], "D001")
        task = records.create(self.project, "task", "未批准", {"write_scope": ["src/"]})[0]
        with self.assertRaises(RHError):
            inquiry.handoff(self.project, "codex", "实现", [], task)

    def test_invalid_questions(self):
        with contextlib.redirect_stderr(io.StringIO()):
            for extra in (["--from","EXP-999"], ["--parent","Q001"], ["--route","unknown"], ["--rival","局部足够"]):
                self.assertNotEqual(cli.main(self.args + extra), 0)
            self.run_cli(*self.args)
            self.assertNotEqual(cli.main(["why","set","Q001","--field","parent=Q001"]), 0)
            self.assertNotEqual(cli.main(["why","set","Q001","--status","answered"]), 0)

    def test_human_request_recorded_by_assistant(self):
        self.run_cli(*self.args, "--proposed-by", "human")
        self.run_cli("hyp", "new", "--title", "背景捷径", "--proposed-by", "ai")
        self.run_cli("idea", "new", "--title", "新方向", "--proposed-by", "human")
        rows = {r["id"]: r for r in Views(self.project).thoughts()}
        self.assertEqual(["human", "ai", "human"], [rows[r]["proposed_by"] for r in ("Q001", "H001", "I001")])
        self.assertEqual("test", rows["Q001"]["author"])

    def test_slice_id_pairing_controls_and_ties(self):
        mod = load_script(SKILLS / "diagnose-failures/scripts/slice_report.py")
        a = [{"id": str(i), "g": i < 20, "v": i} for i in range(60)]
        def analyze(b):
            return mod.analyze({"a": a, "b": b}, "v", [mod.parse_by("g")], "id", False, 5, 0, 0, .1, 0)
        good = analyze([dict(r, v=r["v"] if r["v"] != 0 else 30) for r in reversed(a)])
        self.assertTrue(all(good["review"].values()))
        for bad in (a[:-1], a + [a[0]], [dict(r, id="") for r in a], [dict(r, g=not r["g"]) for r in a]):
            rep = analyze(bad)
            self.assertTrue(rep["warnings"])
            self.assertFalse(any(s["systematic"] for s in rep["slices"]))
        self.assertFalse(analyze([dict(r,v=1) for r in a])["review"]["shared"])

    def test_binary_errors_use_actual_events_and_show_pair_counts(self):
        mod = load_script(SKILLS / "diagnose-failures/scripts/slice_report.py")
        path = self.tmp / "test.json"
        rows = [{"id": i, "correct": int(i > 0)} for i in range(100)]
        path.write_text(json.dumps({"samples":rows}, indent=2))
        self.assertEqual(mod.load_rows(path), rows)

        def analyze(a, b, lower=False):
            return mod.analyze({"a":a, "b":b}, "correct", [], "id", lower, 5, 0, 0, .1, 0, binary=True)
        b = [dict(r, correct=int(r["id"] > 1)) for r in reversed(rows)]
        result = analyze(rows, b)
        self.assertEqual(result["worst"]["common"], ["0"])
        self.assertEqual(result["worst"]["overlap"]["a|b"], dict(
            observed=1, a_only=0, b_only=1, neither=98, expected_if_independent=.02))
        self.assertIn("0.02", mod.render_md(result, []))
        self.assertEqual(analyze(rows, b, True)["worst"]["overlap"]["a|b"]["observed"], 98)
        perfect = [dict(r, correct=1) for r in rows]
        empty = analyze(perfect, perfect)
        self.assertEqual(empty["worst"]["common"], [])
        self.assertIn("未定义", mod.render_md(empty, []))
        with self.assertRaises(SystemExit):
            analyze(rows, [dict(rows[0], correct=.5)])
