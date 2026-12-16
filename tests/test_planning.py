"""Dispatch and plan submission through the CLI, using disposable projects only."""
import contextlib
import io
import json
from unittest.mock import patch

from rh import cli, ledger, notes, planning, records, status
from rh.dashboard.server import Views
from rh.util import RHError, write_json
from tests._util import ProjectCase


def evidence_fixture(p, tid):
    # Synthetic texts and reserved test URLs, unrelated to any actual publication.
    (p / "research/lit").mkdir(exist_ok=True)
    (p / "research/lit/practices.md").write_text("不同医院收治人群可能不一致")
    (p / "scratch/original.txt").write_text("Fixture Paper\nWe grouped\nby hospital before fitting.")
    (p / "scratch/scorer.py").write_text("return missed / positives")
    write_json(p / "research/lit/library.json", [
        dict(key="title:fixturepaper", title="Fixture Paper", verify="verified", retention_tier="full")])
    return dict(task=tid, question="外院哪个类别更容易被漏判", reason="总准确率会掩盖少数类漏判",
                search="测试库按医院分组，论文 grouped by hospital，评测代码 missed / positives",
                criteria="差值区间跨零就保留不确定", analysis="同一类别并排复核漏判和正确样本",
                challenge="两院病例构成不同，按类分别检查", sources=[
                    dict(kind="local", file="research/lit/practices.md", where="临床",
                         quote="不同医院收治人群可能不一致", use="按类别检查"),
                    dict(kind="paper", file="scratch/original.txt", where="Methods",
                         key="title:fixturepaper", url="https://papers.example.org/fixture",
                         quote="We grouped by hospital", use="医院隔离"),
                    dict(kind="code", file="scratch/scorer.py", where="scorer.py:1", version="v1",
                         url="https://code.example.org/v1/scorer.py", quote="missed / positives",
                         use="确认漏判率的分母")])

class PlanningTest(ProjectCase):
    prompt = "换医院后会漏掉少数类别吗？\n先设计方案，限定一小时。"
    plan = ["--summary", "比较各类在两家医院的漏判情况", "--design", "按人分组，报告各类漏判率",
            "--cost", "一张卡一小时", "--guardrail", "评估时不改阈值"]

    def run_cli(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            result = cli.main(list(args))
        self.assertEqual(result, expected, err.getvalue() + out.getvalue())
        return (err if expected else out).getvalue()

    def dispatch(self, *args):
        return json.loads(self.run_cli("task", "dispatch", "--prompt", self.prompt, "--json", *args))

    def evidence(self, tid):
        return evidence_fixture(self.project, tid)

    def test_board_reuses_chat_and_checks_review_version(self):
        tid = self.dispatch()["task_id"]
        repeat = records.create_dispatch(self.project, self.prompt)
        self.assertTrue(repeat["reused"])
        self.assertEqual(tid, repeat["task_id"])
        self.assertEqual(len(notes.list_notes(self.project)), 1)
        with self.assertRaisesRegex(RHError, "evidence"):
            records.submit_task_plan(self.project,tid,summary="没有执行取证流程的方案")
        data = self.evidence(tid)
        self.submit(tid, data)
        views = Views(self.project)
        old = views.dispatches()["dispatches"][0]["review_version"]
        self.assertEqual(old, next(x["review_version"] for x in views.summary()["attention"] if x["id"] == tid))
        records.check_review(records.load(self.project,tid)[0],old)
        records.feedback_task(self.project,tid,"调整方案")
        self.assertFalse(any(x["kind"] == "approval" for x in views.summary()["attention"]))
        data.update(feedback_count=1,response="补上分组置信区间")
        self.submit(tid,data)
        revised = records.load(self.project,tid)[0]
        review=views.dispatches()["dispatches"][0]["human_plan"]["review"]
        self.assertEqual(review["response"],data["response"])
        self.assertEqual(review["criteria"],data["criteria"])
        self.assertEqual([x["use"] for x in review["sources"]],[x["use"] for x in data["sources"]])
        self.assertNotIn("scratch/",str(review))
        for version in (None, "", old):
            with self.assertRaisesRegex(RHError,"更新"):
                records.check_review(revised,version)
        self.assertIsNone(records.approved_scope(self.project,tid))

    def test_pending_plan_cannot_be_changed_through_set(self):
        tid=self.dispatch()["task_id"]
        for args in (["--field","dispatch="],["--field","human_plan=other"],
                     ["--status","in_progress"],["--add","write_scope=src/"]):
            self.run_cli("task","set",tid,*args,expected=2)
        self.assertEqual(records.load(self.project,tid)[0]["status"],"todo")

    def submit(self, tid, data, expected=0, plan=None):
        write_json(self.project / "scratch/plan.json", data)
        return self.run_cli("task", "plan", tid, *(plan or self.plan), "--evidence", "scratch/plan.json",
                            expected=expected)

    def test_chat_and_board_share_one_record(self):
        first = self.dispatch("--budget", "1h", "--owner", "agy_brain")
        tid = first["task_id"]
        self.assertTrue(self.dispatch()["reused"])
        self.run_cli("task", "dispatch", "--prompt", self.prompt, "--budget", "2h", expected=2)
        self.assertEqual(len(records.list_records(self.project, "task")), 1)
        self.assertEqual(len(notes.list_notes(self.project)), 1)
        note = notes.list_notes(self.project)[0]
        self.assertEqual((note["id"], note["via"], note["by"]), (first["note_id"], "chat", "test"))
        task = Views(self.project).dispatches()["dispatches"][0]
        self.assertEqual(task["id"], tid)
        self.assertEqual(task["owner"], "agy_brain")
        self.assertEqual(task["dispatch"]["prompt"], self.prompt)
        self.assertEqual(task["dispatch"]["stage"], "awaiting_plan")
        self.assertIn(tid, status.render(status.compute(self.project, refresh=False)))
        self.assertIsNone(records.approved_scope(self.project, tid))

    def test_board_dispatch_requires_evidence_too(self):
        d = records.create_dispatch(self.project, self.prompt)
        tid = d["task_id"]
        self.assertEqual(self.dispatch()["task_id"], tid)
        self.assertIn("--evidence", self.run_cli("task", "plan", tid, *self.plan, expected=2))
        self.submit(tid, self.evidence(tid))
        self.assertEqual(records.load(self.project, tid)[0]["dispatch"]["stage"], "plan_ready")

    def test_failed_checks_leave_no_partial_plan(self):
        tid = self.dispatch()["task_id"]
        before = records.load(self.project, tid)
        for i in range(3):
            data = self.evidence(tid)
            del data["sources"][i]
            self.submit(tid, data, 2)
        for i, field, invalid in [(0, "quote", "原文不存在的这句话"), (0, "file", ".research/private"),
                                  (1, "key", "unverified"), (1, "url", "missing"),
                                  (2, "version", ""), (2, "use", "待定"), (2, "file", "scratch/missing")]:
            with self.subTest(field=field):
                data = self.evidence(tid)
                data["sources"][i][field] = invalid
                self.submit(tid, data, 2)
        for k in ("criteria", "analysis", "challenge", "reason", "question", "task", "search"):
            data = self.evidence(tid)
            del data[k]
            self.submit(tid, data, 2)
        self.submit(tid, self.evidence("T999"), 2)
        self.submit(tid, self.evidence(tid), 2, self.plan[:-2])
        self.submit(tid, self.evidence(tid), 2, self.plan + ["--guardrail", "多余"] * 4)
        self.assertEqual(before, records.load(self.project, tid))

    def test_snapshots_and_verification(self):
        tid = self.dispatch()["task_id"]
        data = self.evidence(tid)
        (self.project / "scratch/original.txt").write_text("Different Paper\nWe grouped by hospital.")
        self.assertIn("题名", self.submit(tid, data, 2))
        data = self.evidence(tid)
        write_json(self.project / "research/lit/library.json", [])
        data["sources"][1]["verification"] = "scratch/verified.json"
        for state in ("verify_pending", "unverified", "verified"):
            report = {"papers": [{"status": state, "matched": {"title": "Fixture Paper"}}]}
            write_json(self.project / "scratch/verified.json", report)
            self.submit(tid, data, 0 if state == "verified" else 2)
        body = records.load(self.project, tid)[1]
        self.assertIn("Fixture Paper", body)
        self.assertIn("sha256=", body)

    def test_concurrent_feedback_does_not_get_overwritten(self):
        tid = self.dispatch()["task_id"]
        data = self.evidence(tid)
        check = planning.check_plan

        def while_checking(*args):
            result = check(*args)
            records.feedback_task(self.project, tid, "另加一组对照")
            return result

        with patch.object(planning, "check_plan", side_effect=while_checking):
            self.assertIn("任务已变化", self.submit(tid, data, 2))
        task, _, _ = records.load(self.project, tid)
        self.assertEqual(task["dispatch"]["stage"], "changes_requested")
        self.assertIsNone(task["dispatch"]["plan"])
        self.assertEqual(task["dispatch"]["feedback"][0]["text"], "另加一组对照")

    def test_public_locators_and_malformed_verification(self):
        tid = self.dispatch()["task_id"]
        data = self.evidence(tid)
        for bad in ("https://github.com/group/repo", "https://user:pass@host.test/file",
                    "https://host.test/file?token=private", "file:///tmp/file"):
            data["sources"][2]["url"] = bad
            self.assertIn("URL", self.submit(tid, data, 2))
        data = self.evidence(tid)
        data["sources"][1]["verification"] = "scratch/verified.json"
        for malformed in ({"papers": 42}, {"papers": [{"status": "verified", "matched": {"title": 42}}]}):
            write_json(self.project / "scratch/verified.json", malformed)
            self.submit(tid, data, 2)
        self.assertIsNone(records.load(self.project, tid)[0].get("human_plan"))

    def test_review_and_feedback_preserve_history_without_granting_access(self):
        tid = self.dispatch()["task_id"]
        self.run_cli("task", "log", tid, "研究员说明只做直接外测")
        d = self.evidence(tid)
        self.submit(tid, d)
        plan = Views(self.project).dispatches()["dispatches"][0]["human_plan"]
        self.assertIn(d["reason"], plan["design"])
        self.assertNotIn("sha256", str(plan))
        prompt = self.run_cli("handoff", "agy", "--about", tid, "--goal", "复核方案的依据")
        self.assertIn(tid, prompt)
        self.assertIn("只读", prompt)
        self.run_cli("task", "feedback", tid, "也请给我看匹配的正确例")
        self.run_cli("task", "plan", tid, *self.plan, expected=2)
        task = records.load(self.project, tid)[0]
        self.assertEqual(task["dispatch"]["stage"], "changes_requested")
        self.assertEqual(task["dispatch"]["feedback"][0]["via"], "chat")
        self.assertIsNone(records.approved_scope(self.project, tid))
        self.assertIn("feedback_count=1", self.submit(tid, d, 2))
        d["feedback_count"] = 1
        self.assertIn("response", self.submit(tid, d, 2))
        d["response"] = "补上同类正确例，并说明按什么条件配对"
        d["reason"] = "并排看正确例有助于排除背景差异"
        self.submit(tid, d)
        task, body, _ = records.load(self.project, tid)
        self.assertIn("研究员说明只做直接外测", body)
        self.assertIn("总准确率会掩盖", body)
        self.assertIn(d["reason"], body)
        self.assertIn(d["response"], body)
        self.assertEqual(task["dispatch"]["stage"], "plan_ready")
        self.assertEqual(task["status"], "todo")
        with self.assertRaises(RHError):
            ledger.new(self.project, "测试", "other", "不能提前创建实验目录", task=tid, category="infra")
        self.assertFalse(ledger.list_exps(self.project))
        with patch.object(ledger, "load_meta", return_value={"task": tid, "status": "planned", "command": "true"}):
            with self.assertRaisesRegex(RHError, "批准"):
                ledger.run(self.project, "EXP-001")

    def test_read_only_and_ordinary_tasks(self):
        tid = records.create_dispatch(self.project, "只读查证", mode="explore_only")["task_id"]
        self.run_cli("task", "plan", tid, *self.plan, expected=2)
        self.assertIsNone(records.load(self.project, tid)[0].get("human_plan"))
        normal = records.create(self.project, "task", "工具维护")[0]
        self.run_cli("task", "plan", normal, "--summary", "核查脚本输出是否一致")
        self.run_cli("task", "feedback", normal, "不能转成派活", expected=2)
        self.assertNotIn("dispatch", records.load(self.project, normal)[0])
