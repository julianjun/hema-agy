import json
import os
import threading
import unittest
import urllib.error
import urllib.request

from lab import rounds
from lab.dashboard import build_server
from tests._util import PLAN, ProjectCase


class DashboardTest(ProjectCase):
    def setUp(self):
        super().setUp()
        rounds.new_round(self.p, "我想看看小目标是不是特别差")
        self.write("research/rounds/R001/plan.md", PLAN)
        self.httpd, self.app = build_server(self.p, "127.0.0.1", 0)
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


if __name__ == "__main__":
    unittest.main()
