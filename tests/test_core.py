"""Core library: yamlish, records, ledger, workspace adoption, gates, status/trail, CLI."""
import io
import json
import os
import subprocess
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from tests._util import ROOT, ProjectCase

from rh import cli, gates, ledger, records, status, workspace, yamlish
from rh.util import RHError, read_doc, read_json, slugify, write_doc


def rh(*args, cwd=None, env=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([sys.executable, str(ROOT / "bin" / "rh")] + list(args), cwd=cwd, env=e,
                          capture_output=True, text=True, timeout=120)


class YamlishTest(ProjectCase):
    init_project = False

    def test_roundtrip(self):
        data = {"title": "小病灶: 分割", "n": 3, "f": 0.5, "ok": True, "none": None, "tags": ["a", "b c"],
                "nested": {"k": [1, 2], "s": "x: y"}, "mods": [{"name": "A", "addresses": ["OBS-001"]}],
                "text": "line1\nline2", "empty": [], "quoted": "'single'", "hash": "a # b"}
        self.assertEqual(yamlish.load(yamlish.dump(data)), data)

    def test_flow_and_block_scalars(self):
        doc = "a: [1, 'x', \"y\"]\nb: {k: v, n: 2}\nc: |\n  keep\n  lines\nd: >\n  folded\n  text\n# comment\ne: yes\n"
        d = yamlish.load(doc)
        self.assertEqual(d["a"], [1, "x", "y"])
        self.assertEqual(d["b"], {"k": "v", "n": 2})
        self.assertEqual(d["c"], "keep\nlines\n")
        self.assertEqual(d["d"].strip(), "folded text")

    def test_slugify_keeps_cjk(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")
        self.assertTrue(slugify("小病灶 Dice 低").startswith("小病灶"))
        self.assertTrue(slugify("!!!").startswith("item-"))


class RecordsTest(ProjectCase):
    def test_ids_templates_and_logs(self):
        a, pa = records.create(self.project, "hyp", "假设一", {"motivated_by": "OBS-001"})
        b, _ = records.create(self.project, "hyp", "假设二")
        self.assertEqual((a, b), ("H001", "H002"))
        meta, body = read_doc(pa)
        self.assertEqual(meta["status"], "open")
        self.assertEqual(meta["author"], "test")
        records.update(self.project, a, fields={"status": "testing"}, log="开始测试", add={"probes": ["EXP-001"]})
        m, body, _ = records.load(self.project, a)
        self.assertEqual(m["probes"], ["EXP-001"])
        self.assertIn("开始测试", body)
        with self.assertRaises(RHError):
            records.update(self.project, a, fields={"status": "bogus"})
        self.assertIn(("motivated_by", "OBS-001"), records.refs_in(m))
        self.assertEqual([r["id"] for r in records.list_records(self.project, "hyp", "open")], ["H002"])

    def test_human_only_approval(self):
        tid, _ = records.create(self.project, "task", "实现", {"write_scope": ["src/"]})
        with mock.patch("sys.stdin") as stdin:
            stdin.isatty.return_value = False
            with self.assertRaisesRegex(RHError, "人类"):
                records.require_human("批准任务")
        # Even when an agent allocates a PTY (isatty() == True), agent env markers block self-approval
        with mock.patch("sys.stdin") as stdin:
            stdin.isatty.return_value = True
            with mock.patch.dict(os.environ, {"ANTIGRAVITY_AGENT": "1"}, clear=False):
                with self.assertRaisesRegex(RHError, "AI Agent"):
                    records.require_human("批准任务")
            clean_env = {k: v for k, v in os.environ.items() if k not in records.AGENT_ENV_MARKERS}
            with mock.patch.dict(os.environ, clean_env, clear=True):
                records.require_human("批准任务")
        p = rh("task", "approve", tid, cwd=str(self.project))  # blocked inside agent / non-interactive env
        self.assertEqual(p.returncode, 2)
        self.assertEqual(rh("task", "set", tid, "--status", "approved", cwd=str(self.project)).returncode, 2)
        self.approve(tid)
        self.assertEqual(records.approved_scope(self.project, tid), ["src/"])


class LedgerTest(ProjectCase):
    def test_run_success_metrics_and_close(self):
        code = ("import json,os;d=os.environ['RH_EXP_DIR'];"
                "json.dump({'overall':{'dice':0.8},'slices':{'small':{'dice':0.4}}},open(os.path.join(d,'metrics.json'),'w'));"
                "print('hello')")
        hid, _ = records.create(self.project, "hyp", "假设")
        m = ledger.new(self.project, "探针", "probe", "验证某个假设是否成立", command="%s -c %s" % (
            sys.executable, json.dumps(code)), hypothesis=hid, params={"lr": 0.1})
        self.assertEqual(records.load(self.project, hid)[0]["status"], "testing")
        out = ledger.run(self.project, m["id"])
        self.assertEqual(out["status"], "succeeded", out.get("error_summary"))
        self.assertEqual(out["metrics"]["overall"]["dice"], 0.8)
        self.assertEqual(out["metrics"]["slices"]["small"]["dice"], 0.4)
        d = self.project / out["_dir"]
        self.assertIn("hello", (d / "run.log").read_text())
        self.assertTrue((d / "summary.md").is_file())
        with self.assertRaises(RHError):
            ledger.close(self.project, m["id"], "supports", "短")
        ledger.close(self.project, m["id"], "supports", "小目标 Dice 提升明显，支持假设")
        self.assertIn("supports", records.load(self.project, hid)[1])
        self.assertEqual(ledger.review_debt(self.project, hours=0), [])

    def test_cli_preserves_argv_quoting_and_syntax_errors_fail_cleanly(self):
        code = "import json,os;json.dump({'dice':0.7},open(os.path.join(os.environ['RH_EXP_DIR'],'metrics.json'),'w'))"
        p = rh("exp", "new", "--title", "quote", "--kind", "other", "--purpose", "引号与空格必须保留",
               "--", sys.executable, "-c", code, cwd=str(self.project))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(rh("exp", "run", "EXP-001", cwd=str(self.project)).returncode, 0)
        self.assertEqual(ledger.load_meta(self.project, "EXP-001")["metrics"]["overall"]["dice"], 0.7)
        rh("exp", "new", "--title", "syntax", "--kind", "other", "--purpose", "语法错误也要有退出码", "--", "echo (",
           cwd=str(self.project))
        rh("exp", "run", "EXP-002", cwd=str(self.project))
        m = ledger.load_meta(self.project, "EXP-002")
        self.assertEqual(m["status"], "failed")
        self.assertIn("syntax error", m["error_summary"])

    def test_failure_summary_metrics_file_and_lost(self):
        m = ledger.new(self.project, "oom", "other", "确认错误摘要能抓到 OOM",
                       command="%s -c 'raise RuntimeError(\"CUDA out of memory\")'" % sys.executable)
        out = ledger.run(self.project, m["id"])
        self.assertEqual(out["status"], "failed")
        self.assertIn("CUDA out of memory", out["error_summary"])
        m2 = ledger.new(self.project, "official", "repro", "官方代码把结果写到自己的目录",
                        command="mkdir -p out && echo '{\"dice\": 0.9}' > out/res.json", metrics_file="out/res.json")
        self.assertEqual(ledger.run(self.project, m2["id"])["metrics"]["overall"]["dice"], 0.9)
        m3 = ledger.new(self.project, "lost", "other", "模拟服务器重启后进程消失")
        meta = ledger.load_meta(self.project, m3["id"])
        meta.update({"status": "running", "pid": 999999999})
        ledger.save_meta(self.project, meta)
        self.assertEqual(ledger.refresh_one(self.project, m3["id"])["status"], "lost")

    def test_purpose_required_compare_and_import(self):
        with self.assertRaises(RHError):
            ledger.new(self.project, "x", "other", "短")
        a = ledger.new(self.project, "a", "other", "对比用的第一组实验", params={"lr": 0.1, "bs": 8})
        b = ledger.new(self.project, "b", "other", "对比用的第二组实验", params={"lr": 0.2, "bs": 8})
        ledger.set_metrics(self.project, a["id"], sets={"dice": 0.7})
        ledger.set_metrics(self.project, b["id"], sets={"dice": 0.75})
        c = ledger.compare(self.project, a["id"], b["id"])
        self.assertIn("lr", json.dumps(c, ensure_ascii=False))
        old = self.project / "old_runs" / "run1"
        old.mkdir(parents=True)
        (old / "results.json").write_text('{"dice": 0.66}')
        imp = ledger.import_legacy(self.project, "old_runs/run1", title="旧实验")
        self.assertEqual(imp["status"], "imported")
        self.assertEqual(imp["metrics"]["overall"]["dice"], 0.66)


class WorkspaceTest(ProjectCase):
    init_project = False

    def test_init_empty_is_idempotent(self):
        workspace.init(self.project, title="课题")
        workspace.init(self.project, title="课题")
        for d in ("research/observations", "research/hypotheses", "experiments", "scratch"):
            self.assertTrue((self.project / d).is_dir(), d)
        agents = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(agents.count("<!-- rh:begin"), 1)
        self.assertIn("@AGENTS.md", (self.project / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertTrue((self.project / "GEMINI.md").is_file())
        gi = (self.project / ".gitignore").read_text(encoding="utf-8")
        self.assertEqual(gi.count("research-harness"), 2)  # begin + end markers, once

    def test_user_content_in_agents_md_is_preserved(self):
        (self.project / "AGENTS.md").write_text("# 我的规则\n不要动 data/\n", encoding="utf-8")
        workspace.init(self.project)
        t = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("不要动 data/", t)
        self.assertIn("rh:begin", t)

    def test_adopt_messy_folder_and_undo(self):
        (self.project / "notes.md").write_text("old notes")
        (self.project / "train.py").write_text("print(1)")
        (self.project / "model.ckpt").write_bytes(b"x" * 10)
        (self.project / "outputs" / "exp1").mkdir(parents=True)
        (self.project / "outputs" / "exp1" / "metrics.json").write_text('{"acc": 0.9}')
        workspace.init(self.project, title="接手")
        plan = read_json(self.project / ".research" / "adoption_plan.json")
        ops = {o["path"]: o["op"] for o in plan["ops"]}
        self.assertEqual(ops["notes.md"], "move")
        self.assertEqual(ops["train.py"], "review")
        self.assertEqual(ops["model.ckpt"], "register")
        self.assertIn(ops["outputs"], ("import", "register"))
        self.assertTrue((self.project / "notes.md").is_file())  # dry-run: nothing moved yet
        with mock.patch.dict(os.environ, {"RH_ALLOW_AGENT_APPROVAL": "1"}):
            workspace.apply_plan(self.project)
        self.assertFalse((self.project / "notes.md").exists())
        self.assertTrue((self.project / "train.py").exists())  # code is never moved automatically
        self.assertTrue((self.project / "model.ckpt").exists())  # checkpoints are only registered
        issues = workspace.check(self.project)
        self.assertFalse([i for i in issues if i["level"] == "warn" and "train.py" in i["msg"]])
        with mock.patch.dict(os.environ, {"RH_ALLOW_AGENT_APPROVAL": "1"}):
            workspace.undo_adoption(self.project)
        self.assertTrue((self.project / "notes.md").is_file())

    def test_check_flags_clutter(self):
        workspace.init(self.project)
        (self.project / "tmp_debug.py").write_text("x")
        self.assertTrue(any("tmp_debug.py" in i["msg"] for i in workspace.check(self.project)))


class GatesTest(ProjectCase):
    def _charter(self):
        pm = self.project / "research" / "project.md"
        meta, body = read_doc(pm)
        meta.update({"task": "肝脏小病灶分割", "research_questions": ["为何小病灶漏检"], "datasets": ["LiTS"],
                     "metrics": ["dice"]})
        write_doc(pm, meta, body)

    def test_charter(self):
        self.assertFalse(gates.gate_charter(self.project).passed)
        self._charter()
        self.assertTrue(gates.gate_charter(self.project).passed)

    def _alignment(self, verdict="REPRODUCED", state="一致", extra=None):
        e = ledger.new(self.project, "复现", "repro", "复现官方基线结果", command="true")
        ledger.run(self.project, e["id"])
        rows = ["分辨率", "预处理", "归一化", "数据划分", "评价协议", "学习率策略"]
        table = "| 项目 | 论文声明 | 官方代码默认 | 我们实际生效 | 一致性 | 说明 |\n|---|---|---|---|---|---|\n"
        table += "".join("| %s | a | a | a | %s | - |\n" % (r, state) for r in rows)
        meta = {"verdict": verdict, "paper_metric": 0.80, "our_metric": 0.795, "tolerance": 0.01, "repro_exps": [e["id"]]}
        meta.update(extra or {})
        d = self.project / "research" / "baselines" / "nnunet"
        d.mkdir(parents=True, exist_ok=True)
        write_doc(d / "config_alignment.md", meta, "\n" + table)

    def test_baseline_gate(self):
        self._alignment()
        self.assertTrue(gates.gate_baseline(self.project, "nnunet").passed)
        self._alignment(state="不一致")
        self.assertFalse(gates.gate_baseline(self.project, "nnunet").passed)
        self._alignment(state="必要适配")
        self.assertFalse(gates.gate_baseline(self.project, "nnunet").passed)  # needs a human decision
        did, _ = records.create(self.project, "decision", "接受 patch 尺寸适配")
        records.update(self.project, did, fields={"status": "decided"})
        self._alignment(state="必要适配", extra={"adaptations_ack": did})
        self.assertTrue(gates.gate_baseline(self.project, "nnunet").passed)
        self._alignment(extra={"our_metric": 0.70})
        self.assertFalse(gates.gate_baseline(self.project, "nnunet").passed)

    def test_idea_gate_rules(self):
        oid, _ = records.create(self.project, "obs", "失败现象", {"systematic": True})
        hid, _ = records.create(self.project, "hyp", "假设")
        long = "这是一段足够长的描述用于通过门禁"
        iid, _ = records.create(self.project, "idea", "首次将扩散模型用于小病灶", {
            "pain": [oid], "grounded_by": [hid], "assumption": long, "mechanism": "A + B + C 组合模块",
            "abstraction": long, "why_naive_fails": long, "transferable_insight": long,
            "nearest_work": ["某篇论文"], "verdict": "PURSUE"})
        rep = gates.gate_idea(self.project, iid)
        self.assertFalse(rep.passed)  # PURSUE without a supported hypothesis
        msgs = " ".join(i["msg"] for i in rep.items)
        self.assertIn("首次将", msgs)
        self.assertIn("缝合", msgs)
        records.update(self.project, iid, fields={"verdict": "ABANDON"})
        self.assertFalse(gates.gate_idea(self.project, iid).passed)  # ABANDON needs equivalent work
        records.update(self.project, iid, fields={"verdict": "PROBE", "pain": ["OBS-404"]})
        self.assertFalse(gates.gate_idea(self.project, iid).passed)  # pain must exist

    def test_pursue_needs_human_decision(self):
        oid, _ = records.create(self.project, "obs", "失败现象", {"systematic": True})
        hid, _ = records.create(self.project, "hyp", "假设", {"status": "supported"})
        long = "这是一段足够长的描述用于通过门禁"
        iid, _ = records.create(self.project, "idea", "尺度感知旁路", {
            "pain": [oid], "grounded_by": [hid], "assumption": long, "mechanism": long, "abstraction": long,
            "why_naive_fails": long, "transferable_insight": long, "nearest_work": ["CARD-less 参考"],
            "verdict": "PURSUE"})
        rep = gates.gate_idea(self.project, iid)
        self.assertFalse(rep.passed)
        self.assertTrue(any("人类拍板" in i["msg"] and i["level"] == "FAIL" for i in rep.items))
        did, _ = records.create(self.project, "decision", "是否推进", {"related": [iid], "options": ["PURSUE"]})
        self.assertFalse(gates.gate_idea(self.project, iid).passed)  # still open
        records.resolve_decision(self.project, did, "REFINE")
        self.assertFalse(gates.gate_idea(self.project, iid).passed)
        d2 = records.create(self.project, "decision", "再次审议", {"related": [iid]})[0]
        records.resolve_decision(self.project, d2, "PURSUE")
        self.assertFalse(gates.gate_idea(self.project, iid).passed)  # status alone isn't evidence
        self._probe(hid)
        self.assertTrue(gates.gate_idea(self.project, iid).passed)
        d3 = records.create(self.project, "decision", "复核", {"related": [iid]})[0]
        records.resolve_decision(self.project, d3, "PROBE")
        self.assertFalse(gates.gate_idea(self.project, iid).passed)

    def _probe(self, hid):
        e = ledger.new(self.project, "probe", "probe", "test predicted condition", hypothesis=hid, command="true")
        ledger.run(self.project, e["id"])
        ledger.close(self.project, e["id"], "supports", "isolated fixture for linked evidence")

    def test_method_gate(self):
        oid, _ = records.create(self.project, "obs", "失败现象")
        hid, _ = records.create(self.project, "hyp", "假设", {"status": "supported"})
        fields = {k:"足够长的测试用字段以校验门禁" for k in ("assumption", "mechanism", "abstraction",
                                                       "why_naive_fails", "transferable_insight")}
        iid, _ = records.create(self.project, "idea", "想法", dict(fields, verdict="PURSUE", pain=[oid],
                                 grounded_by=[hid], nearest_work=["fixture"]))
        self._probe(hid)
        did = records.create(self.project, "decision", "推进", {"related":[iid]})[0]
        records.resolve_decision(self.project, did, "PURSUE")
        d = self.project / "research" / "method"
        d.mkdir(parents=True, exist_ok=True)
        mods = [{"name": "ScaleHead", "addresses": [oid], "expected_effect": "小病灶 +0.1",
                 "borrowed_from": {"title": "Feature Pyramid Networks for Object Detection", "venue": "CVPR", "year": 2017}},
                {"name": "EdgeLoss", "addresses": [hid], "builds_on": "ScaleHead 暴露边界模糊", "expected_effect": "HD95 -1",
                 "borrowed_from": {"title": "Boundary loss for highly unbalanced segmentation", "venue": "MedIA", "year": 2021}}]
        write_doc(d / "METHOD.md", {"idea": iid, "modules": mods, "framework": "framework.mmd", "reviews": ["h1"]}, "\n# 方法\n")
        (d / "framework.mmd").write_text("graph TD\nScaleHead-->EdgeLoss\n")
        (d / "EXPERIMENT_PLAN.md").write_text("| 实验 |\n| w/o ScaleHead |\n")
        rep = gates.gate_method(self.project)
        self.assertFalse(rep.passed)
        self.assertTrue(any("EdgeLoss" in i["msg"] and i["level"] == "FAIL" for i in rep.items))
        (d / "EXPERIMENT_PLAN.md").write_text("| w/o ScaleHead |\n| w/o EdgeLoss |\n")
        self.assertTrue(gates.gate_method(self.project).passed)


class StatusCliTest(ProjectCase):
    def test_status_stages_and_trail(self):
        oid, _ = records.create(self.project, "obs", "失败", {"systematic": True})
        hid, _ = records.create(self.project, "hyp", "假设", {"motivated_by": oid, "status": "supported"})
        iid, _ = records.create(self.project, "idea", "想法", {"pain": [oid], "grounded_by": [hid]})
        st = status.compute(self.project)
        done = {s["key"]: s["done"] for s in st["stages"]}
        self.assertTrue(done["diagnosis"])
        self.assertFalse(done["hypotheses"])  # no reviewed experiment
        self.assertFalse(done["charter"])
        self.assertEqual(st["next"]["key"], "charter")
        t = status.trail(self.project, iid)
        ids = {n["id"] for n in t["nodes"]}
        self.assertEqual(ids, {iid, oid, hid})
        self.assertIn(oid, status.render_trail(t))

    def test_cli_smoke(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli.main(["obs", "new", "--title", "现象", "--systematic"]), 0)
            self.assertEqual(cli.main(["hyp", "new", "--title", "假设", "--motivated-by", "OBS-001"]), 0)
            self.assertEqual(cli.main(["status"]), 0)
            self.assertEqual(cli.main(["trail", "H001"]), 0)
            self.assertEqual(cli.main(["gate", "charter"]), 1)
            self.assertEqual(cli.main(["referee", "--question", "小病灶漏检的主因是什么", "--claim-a", "下采样分辨率不足",
                                       "--claim-b", "损失函数被大目标主导"]), 0)
            self.assertEqual(cli.main(["check"]), 0)
        self.assertIn("OBS-001", buf.getvalue())
        self.assertEqual(cli.main(["obs", "show", "OBS-404"]), 2)
