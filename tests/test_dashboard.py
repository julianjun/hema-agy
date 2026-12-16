"""Dashboard: JSON views, the guarded human write channel, file whitelist, static page."""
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

    def test_read_only_flag_and_non_loopback(self):
        ro = server.serve(self.project, "127.0.0.1", 0, read_only=True)
        try:
            self.assertFalse(ro.rh_writable)
        finally:
            ro.server_close()

    def test_check_mode(self):
        self.assertEqual(server.main(["--project", str(self.project), "--port", "0", "--check"]), 0)
