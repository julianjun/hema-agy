import http.client
import io
import json
import os
import socketserver
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from lab import rounds
from lab.dashboard import Server, _is_loopback_host, build_server
from tests._util import PLAN, ProjectCase


class MemoryHTTP:
    """Pass serialized requests through the real handler when TCP is prohibited."""

    def __init__(self, server):
        self.server = server
        self.request = io.BytesIO()
        self.sendall = self.request.write

    def makefile(self, mode):
        response = io.BytesIO()
        peer = MemoryPeer(self.request.getvalue(), response)
        self.server.finish_request(peer, self.server.server_address)
        return io.BytesIO(response.getvalue())

    def close(self):
        self.request.close()


class MemoryPeer:
    def __init__(self, request, response):
        self.request = request
        self.sendall = response.write

    def makefile(self, mode, buffering):
        return io.BytesIO(self.request)

    def settimeout(self, timeout):
        pass


class MemoryServer(Server):
    def __init__(self, address, handler):
        socketserver.BaseServer.__init__(self, (address[0], 8765), handler)

    def connect(self, client):
        client.sock = MemoryHTTP(self)

    def serve_forever(self):
        pass

    def shutdown(self):
        pass

    def server_close(self):
        pass


class DashboardTest(ProjectCase):
    def setUp(self):
        super().setUp()
        rounds.new_round(self.p, "我想看看小目标是不是特别差")
        self.write("research/rounds/R001/plan.md", PLAN)
        try:
            self.httpd, self.app = build_server(self.p, "127.0.0.1", 0)
        except PermissionError:
            server = patch("lab.dashboard.Server", MemoryServer)
            server.start()
            self.addCleanup(server.stop)
            self.httpd, self.app = build_server(self.p, "127.0.0.1", 0)
            connect = patch.object(http.client.HTTPConnection, "connect", lambda conn: self.httpd.connect(conn))
            connect.start()
            self.addCleanup(connect.stop)
        self.base = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        super().tearDown()

    def req(self, path, body=None, token=None, origin=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Lab-Token"] = token
        if origin:
            headers["Origin"] = origin
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(r) as resp:
                raw = resp.read()
                return resp.status, raw
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_hematology_reference_downloads(self):
        self.assertEqual(self.req("/api/hematology.md")[0], 404)
        self.write("research/datasets/_Hematology_reference.md", "# 血片")
        self.write("research/datasets/_Hematology_reference.json", '{"datasets": {}}')
        for ext in ("md", "json"):
            code, body = self.req("/api/hematology." + ext)
            self.assertEqual(code, 200)
            path = self.p.root / "research/datasets" / ("_Hematology_reference." + ext)
            self.assertEqual(body, path.read_bytes())
        self.assertEqual(self.req("/api/hematology.tsv")[0], 404)

    def test_page_and_reads(self):
        code, html = self.req("/")
        self.assertEqual(code, 200)
        self.assertNotIn(self.app.token.encode(), html)  # the token is never in the page
        code, raw = self.req("/api/overview")
        self.assertEqual(code, 200)
        o = json.loads(raw)
        self.assertEqual(o["rounds"][0]["id"], "R001")
        code, raw = self.req("/api/round/R001")
        self.assertEqual(code, 200)
        self.assertEqual(len(json.loads(raw)["plan"]["cards"]), 2)
        self.assertEqual(self.req("/static/app.js")[0], 200)
        self.assertEqual(self.req("/static/../__init__.py")[0], 404)

    def test_reading_view_does_not_scan_run_tree(self):
        self.assertEqual(json.loads(self.req("/api/overview")[1])["dashboard_version"], 2)
        self.assertEqual(self.req("/static/notes.js")[0], 200)
        with patch("lab.media.diagnostics", return_value={"E1": []}) as scan:
            detail = json.loads(self.req("/api/round/R001?reading=1")[1])
            self.assertEqual(detail["artifacts"], {})
            scan.assert_not_called()
            self.assertEqual(json.loads(self.req("/api/diagnostics/R001")[1]), {"E1": []})
            scan.assert_called_once_with(self.p, "R001")

    def test_round_report_and_revised_title(self):
        base = "research/rounds/R001/"
        self.write(base + "results.md", """## E1 · 迁移
- **状态**：完成
### 核心结果
|组|值|
|---|---:|
|甲|1|
### 精选图表与实拍样例
- [分割](charts/paired.pdf#page=4) — 看横轴
### 工程与复现细节
一次划分
## E2 · 旧格式
- **主要数字**：旧记录
""")
        self.write(base + "observations.md", "## O1 · 初稿\n- **涉及**：E1")
        self.write(base + "check.md", "## O1\n- **数字**：✓ 已核实\n- **可能是 bug**：无\n- **说法**：一致")
        self.write(base + "reply.md", """## O1 · 修订标题
- **判断**：无异议
- **回应**：已核实
- **现在的说法**：修订导读
### 最终完整表述
修订正文
### 关键证据图
- [实拍](runs/R001/E1/run/sample.png) — 右列为预测
""")
        status, raw = self.req("/api/round/R001")
        self.assertEqual(status, 200)
        data = json.loads(raw)
        x = data["results"]["E1"]
        self.assertIn("|甲|1|", x["core_md"])
        self.assertEqual(x["details_md"], "一次划分")
        self.assertEqual(x["figures"][0], dict(title="分割", path="charts/paired.pdf", page=4, caption="看横轴"))
        self.assertIn("旧记录", data["results"]["E2"]["text"])
        reply = data["reply"]["items"]["O1"]
        self.assertEqual(reply["final_md"], "修订正文")
        self.assertEqual(reply["figures"][0]["caption"], "右列为预测")
        self.assertEqual(data["observations"][0]["title"], "初稿")
        self.assertEqual(json.loads(self.req("/api/overview")[1])["recent"][0]["title"], "修订标题")

    def test_writes_need_token_and_local_origin(self):
        body = {"round": "R001", "decisions": {"E1": ["approved", ""]}}
        self.assertEqual(self.req("/api/approve", body)[0], 403)
        self.assertEqual(self.req("/api/approve", body, token="wrong")[0], 403)
        self.assertEqual(self.req("/api/approve", body, token=self.app.token, origin="http://evil.example")[0], 403)
        self.assertEqual(rounds.approved(self.p, "R001"), [])
        code, raw = self.req("/api/approve", body, token=self.app.token)
        self.assertEqual(code, 200, raw)
        self.assertEqual(rounds.approved(self.p, "R001"), ["E1"])

    def test_started_by_assistant_is_readonly(self):
        os.environ["LAB_AGENT"] = "codex"
        httpd, app = build_server(self.p, "127.0.0.1", 0)
        httpd.server_close()
        self.assertTrue(app.readonly)

    def test_new_round_and_bad_request(self):
        code, raw = self.req("/api/new", {"words": "试试别的"}, token=self.app.token)
        self.assertEqual(code, 200, raw)
        self.assertEqual(json.loads(raw)["round"], "R002")
        code, raw = self.req("/api/approve", {"round": "R001"}, token=self.app.token)
        self.assertEqual(code, 200)  # no decisions is a no-op
        code, raw = self.req("/api/keep", {"round": "R001"}, token=self.app.token)
        self.assertEqual(code, 400)

    def test_answer_codex_from_the_dashboard(self):
        from tests.test_rounds import RESULTS
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        rounds.decide(self.p, "R001", {"E2": ("approved", "")}, via="test")
        self.write("research/rounds/R001/results.md", RESULTS.replace(
            "- **状态**：完成\n- **主要数字**：50 张", "- **状态**：停下问你\n- **问你**：换数据吗？\n- **主要数字**：50 张"))
        body = {"round": "R001", "exp": "E2", "answer": "不换"}
        self.assertEqual(self.req("/api/answer", body)[0], 403)
        code, raw = self.req("/api/answer", body, token=self.app.token)
        self.assertEqual(code, 200, raw)
        self.assertEqual(json.loads(raw)["stage"]["code"], "run")
        detail = json.loads(self.req("/api/round/R001")[1])
        self.assertEqual(detail["answers"]["E2"][-1]["answer"], "不换")

    def test_auth_and_readonly_reasons(self):
        overview = json.loads(self.req("/api/overview")[1])
        self.assertEqual((overview["readonly"], overview["readonly_reason"]), (False, ""))
        for token, expected in ((None, 403), ("bad", 403), (self.app.token, 200)):
            status, raw = self.req("/api/auth", {}, token)
            self.assertEqual(status, expected)
            if status == 200:
                self.assertEqual(json.loads(raw), {"ok": True})
        self.assertEqual(self.req("/api/auth", {}, self.app.token, "http://localhost.evil")[0], 403)
        self.assertEqual(self.req("/api/auth", {}, self.app.token, "http://[::1]")[0], 200)
        self.app.readonly = True
        self.assertEqual(self.req("/api/auth", {}, self.app.token)[0], 403)
        with patch("lab.dashboard.Server"):
            _, app = build_server(self.p, "0.0.0.0", 0)
            self.assertEqual(app.readonly_reason, "host")
            os.environ["LAB_AGENT"] = "codex"
            _, app = build_server(self.p, "127.0.0.1", 0)
            self.assertEqual(app.get("/api/overview")[1]["readonly_reason"], "agent")

    def test_invalid_requests(self):
        self.assertEqual(self.req("/api/sample/onlyone")[0], 404)
        self.assertEqual(self.req("/api/auth", [], self.app.token)[0], 400)
        for host in ("[::1]:8765", "[::1]", "localhost", "127.0.0.1:8888"):
            self.assertTrue(_is_loopback_host(host))
        for host in ("::1", "localhost:bad", "abc@localhost", "localhost.evil", "[::1]x", "[invalid", ""):
            self.assertFalse(_is_loopback_host(host))
        for host, length, expected in (("[::1]:8765", "2", 200), ("evil.local", "2", 403),
                                       ("localhost", "-1", 400), ("localhost", "2097153", 413)):
            conn = http.client.HTTPConnection(*self.httpd.server_address)
            headers = {"Content-Length": length, "Content-Type": "application/json", "Host": host,
                       "X-Lab-Token": self.app.token}
            conn.request("POST", "/api/auth", b"{}", headers)
            with conn.getresponse() as res:
                self.assertEqual(res.status, expected)
                res.read()
            conn.close()

    def test_system_endpoint(self):
        code, raw = self.req("/api/system")
        self.assertEqual(code, 200)
        self.assertTrue({"gpus", "cpu", "memory", "active_runs"} <= json.loads(raw).keys())

    def test_charts_artifacts_and_trash(self):
        base = "research/rounds/R001/charts/"
        self.write(base+"b.svg", "<svg/>")
        self.write(base+"a.png", "png")
        target = self.write("research/outside.png", "secret")
        (self.root / base / "redirect.png").symlink_to(target)
        self.write("runs/R001/E1/test/diag/worst.jpg", "jpg")
        for i in range(52):
            self.write("runs/R001/E1/test/%02d.png" % i, "img")
        detail = json.loads(self.req("/api/round/R001")[1])
        self.assertEqual([c["name"] for c in detail["charts"]], ["a.png", "b.svg"])
        images = detail["artifacts"]["E1"]
        self.assertEqual(len(images), 48)
        self.assertEqual(images[0]["name"], "worst.jpg")
        self.assertEqual(self.req("/api/artifact/"+images[0]["rel"]), (200, b"jpg"))
        for kind in ("chart", "chart-preview"):
            self.assertEqual(self.req("/api/round/R001/"+kind+"/a.png"), (200, b"png"))
        self.assertEqual(self.req("/api/artifact/"+base+"a.png"), (200, b"png"))
        rounds.trash_round(self.p, "R001", "test")
        self.assertEqual(self.req("/api/round/R001/chart/a.png"), (200, b"png"))
        self.assertEqual(self.req("/api/artifact/research/trash/R001/charts/a.png"), (200, b"png"))

    def test_paths_must_stay_in_allowed_trees(self):
        secret = self.write("outside/secret.png", "secret")
        self.write("outside/log.txt", "secret")
        self.write("runs/R001/E1/test/checkpoint.pt", "weight")
        self.write("research/rounds/R001/charts/a.png", "chart")
        (self.root / "research/rounds/R001/charts/x.png").symlink_to(secret)
        (self.root / "runs/R001/E1/redirect").symlink_to(secret.parent)
        for path in ("round/R001/chart/..%2F..%2Fsecret.png", "round/R001/chart/x.png",
                     "round/R001/chart-preview/../secret.png", "artifact/runs/../outside/secret.png",
                     "artifact/runs/R001/E1/test/checkpoint.pt", "artifact/runs/R001/E1/redirect/secret.png",
                     "artifact/outside/secret.png", "run-log/R001/E1/redirect", "run-log/R001/E1/..",
                     "run-log/R001/E1/%2Foutside", "sample/..%2F..%2Foutside/secret.png"):
            self.assertIn(self.req("/api/"+path)[0], (403, 404), path)

    def test_pdf_pages_cache_and_fallback(self):
        path = self.write("research/rounds/R001/charts/a.pdf", "pdf")
        self.write("runs/R001/E1/test/a.pdf", "pdf")
        url = "/api/round/R001/chart-preview/a.pdf"
        with patch("lab.media._count", return_value=2), patch("lab.media._render", return_value=b"png") as render:
            with urllib.request.urlopen(self.base+url+"?page=0") as res:
                self.assertEqual(res.headers["X-Page-Count"], "2")
                self.assertEqual(res.headers.get_content_type(), "image/png")
                self.assertEqual(res.read(), b"png")
            self.assertEqual(self.req(url), (200, b"png"))
            self.assertEqual(render.call_count, 1)
            self.assertEqual(self.req(url+"?page=1")[0], 200)
            path.write_text("new content")
            self.assertEqual(self.req(url)[0], 200)
            self.assertEqual(render.call_count, 3)
            self.assertEqual(self.req(url+"?page=2")[0], 404)
            self.assertEqual(self.req("/api/artifact/runs/R001/E1/test/a.pdf?preview=1&page=1")[0], 200)
        with patch("lab.media._fitz", return_value=None), patch("lab.media.subprocess.run", side_effect=OSError):
            self.assertEqual(self.req(url+"?page=1")[0], 404)

    def test_log_tail_and_limit(self):
        log = self.write("runs/R001/E1/test/log.txt", "".join("输出%d\n" % i for i in range(1100)))
        self.write("runs/R001/E1/test/meta.json", '{"status":"finished"}')
        for query, count in (("", 200), ("?tail=2", 2), ("?tail=2000", 1000)):
            code, raw = self.req("/api/run-log/R001/E1/test"+query)
            self.assertEqual(code, 200)
            result = json.loads(raw)
            self.assertEqual(result["status"], "finished")
            self.assertEqual(result["size_bytes"], log.stat().st_size)
            self.assertTrue(result["truncated"])
            self.assertEqual(result["lines"].splitlines(), log.read_text().splitlines()[-count:])


if __name__ == "__main__":
    unittest.main()
