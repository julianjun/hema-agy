"""Dashboard: JSON views, the guarded human write channel, file whitelist, static page."""
from unittest import mock
import os
import json
import threading
import urllib.error
import urllib.request

from tests._util import ProjectCase

from rh import ledger, records
from rh.dashboard import server
from rh.util import write_json

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class DashboardTest(ProjectCase):
    def setUp(self):
        super().setUp()
        e1 = ledger.new(self.project, "基线", "repro", "复现官方基线的结果")
        ledger.set_metrics(self.project, e1["id"], sets={"dice": 0.8, "hd95": 8.0}, slices=["small:dice=0.4"])
        e2 = ledger.new(self.project, "探针", "probe", "验证分辨率假设是否成立", compare_to=e1["id"])
        ledger.set_metrics(self.project, e2["id"], sets={"dice": 0.82, "hd95": 7.0})
        meta = ledger.load_meta(self.project, e2["id"])
        meta.update({"status": "running", "pid": 999999999})  # a process that does not exist
        ledger.save_meta(self.project, meta)
        records.create(self.project, "decision", "是否换主线", {"blocking": True, "question": "接受显存翻倍吗？"})
        records.create(self.project, "task", "写解码头", {"owner": "codex_coder", "write_scope": ["src/"]})
        h = self.project / ".research" / "handoffs" / "20261210-000000-codex_coder-abcd"
        h.mkdir(parents=True)
        write_json(h / "meta.json", {"tier": "codex_coder", "status": "scope_violation",
                                      "scope_violations": ["configs/base.yaml"]})
        (h / "response.md").write_text("done", encoding="utf-8")
        (self.project / "secret.txt").write_text("top secret", encoding="utf-8")
        self.httpd = server.serve(self.project, "127.0.0.1", 0)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        super().tearDown()

    def get(self, path, method="GET"):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), method=method)
        try:
            with OPENER.open(req, timeout=10) as r:
                return r.status, r.read(), r.headers.get("Content-Type")
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers.get("Content-Type")

    def test_static_and_health(self):
        code, body, ctype = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"/api/summary", body)
        self.assertEqual(json.loads(self.get("/api/health")[1])["ok"], True)

    def test_overview_splitter_and_chinese_text(self):
        def read_utf8(path):
            code, body, ctype = self.get(path)
            self.assertEqual(code, 200, path)
            self.assertIn("charset=utf-8", ctype.lower())
            text = body.decode("utf-8")
            self.assertNotIn("\ufffd", text, path)
            return text

        page = read_utf8("/")
        read_utf8("/reader.css")
        read_utf8("/reader.js")
        self.assertIn("待我处理", page)
        self.assertIn('id="overview-results"', page)
        self.assertIn('id="overview-desk"', page)
        splitter = page.split('id="overview-splitter"', 1)[-1].split(">", 1)[0]
        for attribute in ('role="separator"', 'tabindex="0"', 'aria-orientation="vertical"',
                          'aria-controls="overview-results overview-desk"', 'aria-valuenow="50"'):
            self.assertIn(attribute, splitter)

    def test_preview_forwarding_uses_bound_port(self):
        with mock.patch.object(server, "serve") as serve, mock.patch("builtins.print") as output:
            serve.return_value.server_address = ("127.0.0.1", 45678)
            serve.return_value.rh_writable = False
            self.assertEqual(server.main(["--host", "127.0.0.1", "--port", "0", "--read-only"]), 0)
        lines = "\n".join(call.args[0] for call in output.call_args_list)
        self.assertIn("http://127.0.0.1:45678", lines)
        self.assertIn("ssh -L 45678:127.0.0.1:45678", lines)

    def test_bundled_guide(self):
        self.assertIn("## 今天就能用", json.loads(self.get("/api/guide")[1]))
        self.assertEqual(self.get("/guide-preview.png")[2], "image/png")
        self.assertEqual(self.get("/api/guide/../secret.txt")[0], 404)

    def test_summary_pins_human_attention_without_writing(self):
        before = ledger.load_meta(self.project, "EXP-002")
        code, body, _ = self.get("/api/summary")
        self.assertEqual(code, 200)
        s = json.loads(body)
        kinds = [a["kind"] for a in s["attention"]]
        self.assertEqual(kinds[0] in ("decision", "violation"), True)
        for k in ("decision", "approval", "violation", "lost"):
            self.assertIn(k, kinds)
        self.assertEqual(len(s["stages"]), 8)
        self.assertEqual(ledger.load_meta(self.project, "EXP-002")["status"], before["status"])  # still "running"

    def test_experiment_matrix_and_detail(self):
        d = json.loads(self.get("/api/experiments")[1])
        self.assertEqual(d["metrics"], ["dice", "hd95"])
        self.assertEqual(d["directions"], {"dice": "higher", "hd95": "lower"})
        self.assertEqual(d["slices"], ["small"])
        row = next(r for r in d["rows"] if r["id"] == "EXP-002")
        self.assertEqual(row["compare_to"], "EXP-001")
        self.assertEqual(row["pid_state"], "probably-lost")
        det = json.loads(self.get("/api/experiments/EXP-001")[1])
        self.assertEqual(det["meta"]["metrics"]["slices"]["small"]["dice"], 0.4)
        self.assertEqual(self.get("/api/experiments/EXP-999")[0], 404)

    def test_research_trail_handoffs(self):
        r = json.loads(self.get("/api/research")[1])
        self.assertEqual(r["decision"][0]["id"], "D001")
        self.assertIn("lit_coverage", r)
        t = json.loads(self.get("/api/trail/D001")[1])
        self.assertEqual(t["root"], "D001")
        ho = json.loads(self.get("/api/handoffs")[1])
        self.assertEqual(ho[0]["scope_violations"], ["configs/base.yaml"])

    def test_file_whitelist_and_traversal(self):
        code, body, ctype = self.get("/api/file?path=.research/handoffs/20261210-000000-codex_coder-abcd/response.md")
        self.assertEqual((code, body), (200, b"done"))
        self.assertIn("text/plain", ctype)
        for bad in ("secret.txt", "research/../secret.txt", "/etc/passwd", "experiments/../../etc/passwd",
                    ".research/approvals.jsonl", ""):
            self.assertEqual(self.get("/api/file?path=" + urllib.request.quote(bad))[0], 403, bad)

    def test_read_only_methods(self):
        for m in ("PUT", "DELETE"):
            self.assertEqual(self.get("/api/summary", m)[0], 405)
        self.assertEqual(self.get("/api/notes", "POST")[0], 403)  # no token, no JSON

    def post(self, path, body, token=None, headers=None, host=None):
        data = json.dumps(body).encode("utf-8")
        h = {"Content-Type": "application/json", "X-RH-Token": self.httpd.rh_token if token is None else token}
        h.update(headers or {})
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, method="POST", headers=h)
        if host:
            req.add_unredirected_header("Host", host)
        try:
            with OPENER.open(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_page_carries_token_and_writes_need_it(self):
        _, body, _ = self.get("/")
        self.assertIn(('content="%s"' % self.httpd.rh_token).encode(), body)
        self.assertEqual(body.count(self.httpd.rh_token.encode()), 1)  # only the meta tag, never the page's own sentinel check
        self.assertEqual(self.post("/api/notes", {"text": "x"}, token="wrong")[0], 403)
        self.assertEqual(self.post("/api/notes", {"text": "x"}, headers={"Content-Type": "text/plain"})[0], 403)
        self.assertEqual(self.post("/api/notes", {"text": "x"}, headers={"Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.post("/api/notes", {"text": "x"}, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.post("/api/notes", {"text": "x"}, host="attacker.example:%d" % self.port)[0], 403)
        code, res = self.post("/api/notes", {"text": "小病灶 Dice 方差很大", "type": "question", "about": ["EXP-001"]},
                              headers={"Origin": "http://127.0.0.1:%d" % self.port, "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(code, 200, res)
        nid = res["result"]["id"]
        self.assertEqual(res["result"]["by"], "human")
        self.assertEqual(self.post("/api/notes/" + nid, {"op": "pin"})[0], 200)
        ns = json.loads(self.get("/api/notes")[1])
        self.assertTrue(ns["notes"][0]["pinned"])
        story = json.loads(self.get("/api/story/EXP-001")[1])
        self.assertEqual(story["notes"][0]["id"], nid)
        self.assertEqual(self.post("/api/notes/N0404", {"op": "done"})[0], 400)
        self.assertEqual(self.post("/api/nope", {})[0], 404)

    def test_approve_and_decide_from_dashboard(self):
        code, res = self.post("/api/tasks/T001/approve", {"note": "范围合理"}, headers={"User-Agent": "TestBrowser/1"})
        self.assertEqual(code, 200, res)
        self.assertEqual(records.approved_scope(self.project, "T001"), ["src/"])
        meta, _, _ = records.load(self.project, "T001")
        self.assertEqual((meta["status"], meta["approved_via"]), ("approved", "dashboard"))
        j = (self.project / ".research" / "approvals.jsonl").read_text(encoding="utf-8")
        self.assertIn('"via": "dashboard"', j)
        self.assertIn("TestBrowser/1", j)
        self.assertEqual(self.post("/api/tasks/T001/approve", {})[0], 400)  # already approved
        code, res = self.post("/api/decisions/D001/resolve", {"option": "不接受，先做轻量版", "note": "显存有限"})
        self.assertEqual(code, 200, res)
        self.assertEqual(records.load(self.project, "D001")[0]["decided_option"], "不接受，先做轻量版")
        self.assertEqual(self.post("/api/decisions/D001/resolve", {"option": "x"})[0], 400)  # no longer open
        s = json.loads(self.get("/api/summary")[1])
        self.assertFalse([a for a in s["attention"] if a["kind"] in ("approval", "decision")])

    def test_web_courier_and_timeline_views(self):
        code, res = self.post("/api/web/build", {"mode": "survey", "topic": "肝脏小病灶", "extra": "只看近三年"})
        self.assertEqual(code, 200, res)
        wid = res["result"]["id"]
        s = json.loads(self.get("/api/summary")[1])
        self.assertTrue(any(a["kind"] == "courier" and a["id"] == wid for a in s["attention"]))
        pk = json.loads(self.get("/api/web/" + wid)[1])
        self.assertIn("只看近三年", pk["full"])
        code, res = self.post("/api/web/%s/reply" % wid, {"text": "```paper\ntitle: A Real Paper\nyear: 2024\n```"})
        self.assertEqual((code, res["result"]["parsed_papers"]), (200, 1))
        self.assertEqual(self.post("/api/direction", {"text": "转向不确定性估计", "why": "Baseline 已饱和"})[0], 200)
        tl = json.loads(self.get("/api/timeline")[1])
        self.assertTrue(any(e["kind"] == "direction" for e in tl))
        self.assertTrue(any(e["kind"] == "web" for e in tl))
        self.assertIn("exists", json.loads(self.get("/api/atlas")[1]))

    def test_literature_hub_writes_only_on_isolated_server(self):
        from rh import cards
        from rh.lit import intake, library
        os.environ["RH_CARDS_HOME"] = str(self.tmp/"isolated-cards")
        citation={"status":"verified","matched":{"title":"An Inbox Example","venue":"Diagnostics",
                  "year":2025,"abstract":"Dataset overview","doi":"10.3390/mock"}}
        with mock.patch.object(intake.V,"verify_one",return_value=citation):
            code,res=self.post("/api/lit/add",{"target":"10.3390/mock"})
        self.assertEqual(code,200,res)
        key=res["result"]["key"]
        self.assertEqual(json.loads(self.get("/api/web")[1])["n_inbox"],1)
        self.assertTrue(any(x["kind"]=="lit_triage" for x in json.loads(self.get("/api/summary")[1])["attention"]))
        self.assertEqual(self.post("/api/lit/triage",{"key":key,"tier":"full"},token="invalid")[0],403)
        self.assertEqual(self.post("/api/lit/triage",{"op":"reject_all_warn"})[0],200)
        self.assertEqual(json.loads(self.get("/api/lit/hub")[1])["rejected_count"],1)
        self.assertEqual(self.post("/api/lit/triage",{"op":"restore","key":key})[0],200)
        self.assertEqual(self.post("/api/lit/triage",{"key":key,"tier":"partial","focus":"med_data"})[0],200)
        row=library.hub(self.project)["library"]["partial"][0]
        self.assertEqual((row["by"],row["via"]),("human","dashboard"))
        self.assertFalse(cards.all_cards())

    def test_read_only_flag_and_non_loopback(self):
        ro = server.serve(self.project, "127.0.0.1", 0, read_only=True)
        try:
            self.assertFalse(ro.rh_writable)
        finally:
            ro.server_close()

    def test_question_and_prompt_read_views(self):
        self.assertEqual(json.loads(self.get("/api/questions")[1]), [])
        self.assertEqual(json.loads(self.get("/api/thoughts")[1]), [])
        code, body, _ = self.get("/api/brief?to=agy&about=EXP-001")
        self.assertEqual(code, 200)
        self.assertIn("只读咨询", json.loads(body)["text"])
        self.assertIn("EXP-001", json.loads(body)["text"])
        self.assertNotEqual(self.get("/api/brief?to=other")[0], 200)
        before = json.loads(self.get("/api/summary")[1])
        self.assertEqual(before["advice"], [])
        self.assertIn("D001", [a["id"] for a in before["attention"]])
        self.assertEqual(before["questions"], [])

    def test_check_mode(self):
        self.assertEqual(server.main(["--project", str(self.project), "--port", "0", "--check"]), 0)

    def test_human_dispatch_plan_feedback_and_digest_flow(self):
        # 1. Human dispatches an experiment idea in plain language from the dashboard
        code, res = self.post("/api/dispatch", {
            "prompt": "探索预训练基础模型与小专家模型跨数据集零微调直接 PK，看看谁泛化更稳",
            "mode": "plan_first",
            "assignee": "auto",
            "budget_hint": "2张卡1小时内",
            "about": ["EXP-001"],
        })
        self.assertEqual(code, 200, res)
        tid = res["result"]["task_id"]
        self.assertTrue(tid.startswith("T"))
        # Status surfaces the new dispatch prominently to AI
        st_txt = server.status.render(server.status.compute(self.project, refresh=False))
        self.assertIn("人类看板派活", st_txt)
        self.assertIn(tid, st_txt)

        # 2. AI submits a human-friendly plan with key anti-misunderstanding guardrails
        from tests.test_planning import evidence_fixture
        evidence = evidence_fixture(self.project,tid)
        write_json(self.project/"scratch/sources.json",evidence)
        records.submit_task_plan(
            self.project, tid, evidence="scratch/sources.json",
            summary="在 PBC 训练冻结分类头，零微调直测三大外库对比大模型与小专家模型",
            design="FoundationNet-S / DINOv2-S vs ConvNeXt-Tiny，主看五类宏 F1",
            guardrails=["按患者隔离测试集防泄漏", "长短边比>1.02等比补边到224"],
            cost="2×3090 约 25 分钟",
            write_scope=["src/", "scripts/"],
        )
        s = json.loads(self.get("/api/summary")[1])
        ap = next(a for a in s["attention"] if a["id"] == tid and a["kind"] == "approval")
        self.assertIn("按患者隔离测试集防泄漏", ap["human_plan"]["guardrails"])

        # 3. Human requests a small revision, then approves, then completes
        self.assertEqual(self.post(f"/api/tasks/{tid}/feedback", {"text": "加上 OtherNet 一起比"})[0], 200)
        evidence.update(feedback_count=1,response="新增 OtherNet")
        write_json(self.project/"scratch/sources.json",evidence)
        records.submit_task_plan(
            self.project, tid, evidence="scratch/sources.json", design="按患者隔离比较五类宏 F1", cost="一小时内",
            summary="补充 OtherNet 后五模型零微调三外库对比",
            guardrails=["按患者隔离测试集防泄漏"],
            write_scope=["src/", "scripts/"],
        )
        current = json.loads(self.get("/api/dispatches")[1])["dispatches"][0]
        self.assertEqual(self.post(f"/api/tasks/{tid}/approve",
                                   {"note":"同意开跑","review_version":current["review_version"]})[0],200)

        # 4. AI logs a research experiment linked to the dispatch, with human digest + CSV table + figure
        e_res = ledger.new(
            self.project, "五模型跨库零微调对比", "main", "对比五模型外库宏 F1",
            task=tid, why_human="验证基础大模型在未见中心上是否真比小专家模型更稳",
            how_brief="PBC 源端训练线性头 → KU / WBCBench 零微调直测",
            guardrails=["KU 测试集 55 位患者严格隔离"],
            headline_metrics=["macro_f1"],
        )
        exp_dir = self.project / e_res["_dir"]
        (exp_dir / "summary_table.csv").write_text("model,macro_f1\nFoundationNet,0.81\nConvNeXt,0.74\n", encoding="utf-8")
        (exp_dir / "confusion.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        meta = ledger.load_meta(self.project, e_res["id"])
        meta["status"] = "succeeded"
        ledger.save_meta(self.project, meta)
        ledger.set_metrics(self.project, e_res["id"], sets={"macro_f1": 0.81, "setup_s": 1.2, "num_pairs": 500})
        ledger.close(self.project, e_res["id"], "supports", "大模型宏 F1 领先 +0.07",
                     takeaway="基础大模型在外库零微调宏 F1 领先小专家模型 7 个点，主要赢在染色变化较大的淋巴细胞。")

        # 5. Also add an infra tool test and verify separation in experiments & milestones
        e_inf = ledger.new(self.project, "检索索引耗时测试", "other", "测试本地检索速度", category="infra")
        m_inf = ledger.load_meta(self.project, e_inf["id"])
        m_inf["status"] = "succeeded"
        ledger.save_meta(self.project, m_inf)

        exps_view = json.loads(self.get("/api/experiments")[1])
        self.assertGreaterEqual(exps_view["category_counts"]["infra"], 1)
        det = json.loads(self.get("/api/experiments/" + e_res["id"])[1])
        self.assertEqual(det["human"]["headline_metrics"], ["macro_f1"])
        self.assertTrue(any("confusion.png" in f for f in det["human"]["figures"]))
        self.assertEqual(det["table_previews"][0]["headers"], ["model", "macro_f1"])

        disps = json.loads(self.get("/api/dispatches")[1])
        d_card = next(x for x in disps["dispatches"] if x["id"] == tid)
        self.assertEqual(d_card["experiments"][0]["id"], e_res["id"])

        ms = json.loads(self.get("/api/milestones")[1])
        self.assertEqual(ms["hidden_infra_exps"], 1)
        mile_ids = [m["id"] for m in ms["milestones"]]
        self.assertIn(e_res["id"], mile_ids)
        self.assertNotIn(e_inf["id"], mile_ids)

        self.assertEqual(self.post(f"/api/tasks/{tid}/complete", {"note": "满意归档"})[0], 200)
        self.assertEqual(records.load(self.project, tid)[0]["status"], "done")

    def test_findings_wall_and_constraints_are_human_curated(self):
        """docs/UI_RULES.md: AI records what it saw, never a next step; only the person curates."""
        from rh import constraints, findings
        fid = findings.new_finding(self.project, "小目标在下采样后被漏掉", {
            "plain": "很小的目标常被模型漏掉", "exps": ["EXP-001"], "expected": "召回与目标大小无关",
            "observed": "小目标召回只有 0.4", "magnitude": "比大目标低 0.4", "salience": "high"})
        low = findings.new_finding(self.project, "日志里出现一条无害的警告", {"observed": "一条警告", "salience": "low"})
        with self.assertRaises(Exception):
            findings.new_finding(self.project, "带了建议的发现条目", {"observed": "x", "下一步": "换模型"})
        v = json.loads(self.get("/api/findings")[1])
        self.assertEqual([r["id"] for r in v["findings"]], [fid])
        self.assertEqual([r["id"] for r in v["folded"]], [low])
        for r in v["findings"] + v["folded"]:
            self.assertFalse(set(r) & set(findings.NO_NEXT))
            self.assertFalse([k for k in r if k.startswith("_")])
        self.assertEqual(self.post("/api/curate", {"id": fid, "op": "star"}, token="bad")[0], 403)
        self.assertEqual(self.post("/api/curate", {"id": fid, "op": "star"})[0], 200)
        self.assertEqual(self.post("/api/curate", {"id": "EXP-001", "op": "star"})[0], 400)
        code, res = self.post("/api/curate", {"id": fid, "op": "promote"})
        self.assertEqual(code, 200, res)
        pid = res["result"]["text"]
        self.assertTrue(pid.startswith("PAIN-"))
        self.assertEqual(self.post("/api/curate", {"id": fid, "op": "promote"})[0], 400)  # only once
        self.assertEqual(self.post("/api/curate", {"id": pid, "op": "judge", "text": "pending"})[0], 400)
        self.assertEqual(self.post("/api/curate", {"id": low, "op": "dismiss"})[0], 200)
        with self.assertRaises(Exception):  # the AI may not re-raise what the person dismissed
            findings.new_finding(self.project, "日志里出现一条无害警告", {"observed": "同一条警告"})
        v = json.loads(self.get("/api/findings")[1])
        self.assertTrue(v["findings"][0]["starred"])
        self.assertEqual([r["id"] for r in v["dismissed"]], [low])
        self.assertEqual((v["pains"][0]["id"], len(v["pains"][0]["criteria"])), (pid, 4))
        self.assertIn("standing", v["verdicts"])
        self.assertNotIn("pending", v["verdicts"])
        self.assertEqual(self.post("/api/curate", {"id": pid, "op": "judge", "text": "needs_evidence"})[0], 200)
        self.assertEqual(records.load(self.project, pid)[0]["verdict"], "needs_evidence")
        focus = (self.project / "research" / "HUMAN_FOCUS.md").read_text(encoding="utf-8")
        self.assertIn(fid, focus)
        with mock.patch.dict(os.environ, {"RH_AGENT": "codex_coder"}):
            with self.assertRaises(Exception):
                findings.curate(self.project, fid, "unstar")
            with self.assertRaises(Exception):
                constraints.retire(self.project, "C1", "AI 想撤销")

        code, res = self.post("/api/constraints", {"text": "单次实验不超过一张卡一天", "kind": "compute"})
        self.assertEqual((code, res["result"]["by"], res["result"]["via"]), (200, "human", "dashboard"))
        cid = res["result"]["id"]
        s = json.loads(self.get("/api/summary")[1])
        self.assertEqual(s["hard_constraints"][0]["text"], "单次实验不超过一张卡一天")
        self.assertEqual([f["key"] for f in s["funnel"]], ["constraints", "lit", "explore", "findings", "pains", "method"])
        self.assertEqual(self.post("/api/constraints/%s/retire" % cid, {})[0], 400)  # a reason is required
        self.assertEqual(self.post("/api/constraints/%s/retire" % cid, {"reason": "导师放宽了"})[0], 200)
        self.assertFalse(json.loads(self.get("/api/constraints")[1])["active"])
        page = self.get("/")[1].decode("utf-8")
        for needle in ('data-tab="findings"', "/api/curate", "/api/constraints"):
            self.assertIn(needle, page)
