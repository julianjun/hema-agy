"""Bridges under mock agy/codex: transports, Read-Only First, scope checks, timeouts, degradation, handoffs."""
import io
import json
import os
import subprocess
import sys
import time
from contextlib import redirect_stdout
from pathlib import Path

from tests._util import MOCK_CODEX_MODEL_OVERRIDES, ROOT, ProjectCase

from rh import bridges, records
from rh.bridges.common import EXIT_SCOPE, EXIT_TIMEOUT, EXIT_UNAVAILABLE
from rh.util import RHError, read_json


def _task(project, scope, title="实现多尺度特征"):
    tid, _ = records.create(project, "task", title, {"owner": "codex_coder", "write_scope": scope})
    return tid


class CodexBridgeTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.install_mock("codex")

    def test_critic_readonly_call_records_full_handoff(self):
        (self.project / "research" / "notes.md").write_text("baseline 记录", encoding="utf-8")
        meta = bridges.call("codex", "codex_critic", "审查基线对齐", purpose="review",
                            files=["research/notes.md"])
        self.assertEqual(meta["status"], "ok")
        self.assertEqual(meta["access"], "read-only")
        self.assertEqual(meta["thread_id"], "th-0001")
        d = self.project / meta["handoff_dir"]
        for name in ("request.md", "context_manifest.json", "response.md", "meta.json", "response.json"):
            self.assertTrue((d / name).is_file(), name)
        self.assertEqual(read_json(d / "response.json"), {"fatal": 0, "major": 1})
        manifest = read_json(d / "context_manifest.json")
        self.assertEqual(manifest["files"][0]["path"], "research/notes.md")
        self.assertTrue(manifest["files"][0]["sha256"])
        call = self.mock_calls()[-1]
        argv = call["argv"]
        self.assertEqual(argv[0], "exec")
        self.assertIn("--json", argv)
        self.assertEqual(argv[argv.index("--sandbox") + 1], "read-only")
        self.assertEqual(argv[argv.index("-m") + 1], meta["model"])
        self.assertIn('model_reasoning_effort="xhigh"', argv)
        self.assertNotIn("mcp-server", argv)
        self.assertEqual(argv[-1], "-")
        self.assertIn("审查基线对齐", call["stdin"])  # prompt travels on stdin, not argv
        self.assertIn("只读", call["stdin"])
        self.assertNotIn("<prompt:stdin>", json.dumps(call["argv"]))

    def test_critic_can_never_write(self):
        tid = _task(self.project, ["src/"])
        self.approve(tid)
        with self.assertRaises(RHError):
            bridges.call("codex", "codex_critic", "改代码", purpose="implement", task_id=tid, want_write=True)

    def test_debug_purpose_forces_readonly(self):
        tid = _task(self.project, ["src/"])
        self.approve(tid)
        with self.assertRaisesRegex(RHError, "配置与假设差异清单"):
            bridges.call("codex", "codex_coder", "修 bug", purpose="debug", task_id=tid, want_write=True)

    def test_write_requires_human_approved_task(self):
        with self.assertRaisesRegex(RHError, "--task"):
            bridges.call("codex", "codex_coder", "x", purpose="implement", want_write=True)
        tid = _task(self.project, ["src/"])
        with self.assertRaisesRegex(RHError, "尚未被人类批准"):
            bridges.call("codex", "codex_coder", "x", purpose="implement", task_id=tid, want_write=True)
        # editing frontmatter by hand is not an approval: the journal is checked too
        records.update(self.project, tid, fields={"status": "approved", "approved_by": "agent"})
        with self.assertRaisesRegex(RHError, "approvals.jsonl"):
            bridges.call("codex", "codex_coder", "x", purpose="implement", task_id=tid, want_write=True)

    def test_scope_widened_after_approval_is_refused(self):
        tid = _task(self.project, ["src/"])
        self.approve(tid)
        records.update(self.project, tid, fields={"write_scope": ["src/", "configs/"]})
        with self.assertRaisesRegex(RHError, "重新批准"):
            bridges.call("codex", "codex_coder", "x", purpose="implement", task_id=tid, want_write=True)

    def test_approved_write_inside_scope(self):
        tid = _task(self.project, ["src/"])
        self.approve(tid)
        os.environ["MOCK_CODEX_MODE"] = "write"
        meta = bridges.call("codex", "codex_coder", "实现", purpose="implement", task_id=tid, want_write=True)
        self.assertEqual(meta["status"], "ok", meta)
        self.assertEqual(meta["access"], "workspace-write")
        self.assertIn("src/model.py", meta["changed_files"])
        self.assertEqual(meta["scope_violations"], [])
        argv = self.mock_calls()[-1]["argv"]
        self.assertEqual(argv[argv.index("--sandbox") + 1], "workspace-write")
        tmeta, tbody, _ = records.load(self.project, tid)
        self.assertIn(meta["id"], tbody)  # the task log links the handoff

    def test_write_outside_scope_is_flagged(self):
        tid = _task(self.project, ["src/"])
        self.approve(tid)
        os.environ["MOCK_CODEX_MODE"] = "write_outside"
        meta = bridges.call("codex", "codex_coder", "实现", purpose="implement", task_id=tid, want_write=True)
        self.assertEqual(meta["status"], "scope_violation")
        self.assertEqual(meta["exit"], EXIT_SCOPE)
        self.assertIn("configs/base.yaml", meta["scope_violations"])

    def test_any_change_during_readonly_is_a_violation(self):
        os.environ["MOCK_CODEX_MODE"] = "write"
        meta = bridges.call("codex", "codex_critic", "只读审查", purpose="review")
        self.assertEqual(meta["status"], "scope_violation")
        self.assertIn("src/model.py", meta["scope_violations"])

    def test_timeout_kills_process_group(self):
        os.environ["MOCK_CODEX_MODE"] = "sleep"
        t0 = time.time()
        meta = bridges.call("codex", "codex_critic", "慢", purpose="review", timeout=1.5)
        self.assertLess(time.time() - t0, 20)
        self.assertEqual(meta["status"], "timeout")
        self.assertEqual(meta["exit"], EXIT_TIMEOUT)

    def test_missing_binary_is_unavailable(self):
        os.environ["RH_CODEX_BIN"] = str(self.bindir / "does-not-exist")
        meta = bridges.call("codex", "codex_critic", "x", purpose="review")
        self.assertEqual(meta["status"], "unavailable")
        self.assertEqual(meta["exit"], EXIT_UNAVAILABLE)

    def test_auth_error_degrades_with_hint(self):
        os.environ["MOCK_CODEX_MODE"] = "auth"
        meta = bridges.call("codex", "codex_critic", "x", purpose="review")
        self.assertEqual(meta["status"], "unavailable")
        self.assertIn("登录", meta["error"])

    def test_turn_failed_is_error_not_answer(self):
        os.environ["MOCK_CODEX_MODE"] = "fail"
        meta = bridges.call("codex", "codex_critic", "x", purpose="review")
        self.assertEqual(meta["status"], "error")
        self.assertIn("stream disconnected", meta["error"])

    def test_model_error_hint_names_env_override(self):
        os.environ["MOCK_CODEX_MODE"] = "model"
        meta = bridges.call("codex", "codex_critic", "x", purpose="review")
        self.assertEqual(meta["status"], "error")
        self.assertIn("RH_TIER_CODEX_CRITIC_MODEL", meta["error"])

    def test_resume_reuses_thread_and_reasserts_sandbox(self):
        first = bridges.call("codex", "codex_critic", "第一轮", purpose="review")
        second = bridges.call("codex", "codex_critic", "追问", purpose="review", resume=first["id"])
        self.assertEqual(second["status"], "ok")
        argv = self.mock_calls()[-1]["argv"]
        self.assertEqual(argv[:3], ["exec", "resume", "th-0001"])
        self.assertIn('sandbox_mode="read-only"', argv)
        self.assertEqual(second["resume_of"], first["id"])
        with self.assertRaises(RHError):
            bridges.call("codex", "codex_coder", "换人续接", purpose="review", resume=first["id"])

    def test_old_codex_version_warns(self):
        os.environ["MOCK_CODEX_VERSION"] = "0.120.0"
        meta = bridges.call("codex", "codex_critic", "x", purpose="review")
        self.assertIn("warning", meta)

    def test_env_overrides_model_and_rejects_unknown_effort(self):
        os.environ["RH_TIER_CODEX_CRITIC_MODEL"] = "gpt-custom"
        meta = bridges.call("codex", "codex_critic", "x", purpose="review")
        self.assertEqual(meta["model"], "gpt-custom")
        with self.assertRaisesRegex(RHError, "effort"):
            bridges.call("codex", "codex_critic", "x", purpose="review", effort="turbo")

    def test_tier_cli_mismatch(self):
        with self.assertRaises(RHError):
            bridges.call("agy", "codex_critic", "x")

    def test_dynamic_codex_latest_model_resolution(self):
        for key in MOCK_CODEX_MODEL_OVERRIDES:
            os.environ.pop(key)
        chome = self.tmp / "codex-home"
        chome.mkdir()
        config_path = chome / "config.toml"
        config_path.write_text('model = "gpt-9.10-sol"\n', encoding="utf-8")
        cache = chome / "models_cache.json"
        cache.write_text(json.dumps({
            "models": [
                {"slug": "gpt-9.9-sol", "visibility": "list"},
                {"slug": "gpt-9.10-astra", "visibility": "list"},
                {"slug": "gpt-9.9-astra", "visibility": "list"},
            ]
        }), encoding="utf-8")
        os.environ["CODEX_HOME"] = str(chome)
        for tier, expected in (("codex_critic", "gpt-9.10-astra"), ("codex_coder", "gpt-9.10-sol")):
            with self.subTest(tier=tier):
                meta = bridges.call("codex", tier, "x")
                self.assertEqual(meta["model"], expected)
                self.assertEqual(meta["model_resolved_by"], "listing")
                argv = self.mock_calls()[-1]["argv"]
                self.assertEqual(argv[argv.index("-m") + 1], expected)

        config_path.write_text('model = "gpt-9.10"\n', encoding="utf-8")
        cache.write_text('{"models": []}', encoding="utf-8")
        for tier in ("codex_critic", "codex_coder"):
            with self.subTest(tier=tier):
                with self.assertRaisesRegex(RHError, "no matching model in the local Codex model catalog"):
                    bridges.call("codex", tier, "x")

    def test_cli_entry_exit_codes(self):
        env = dict(os.environ)
        script = ROOT / "scripts" / "bridges" / "call_codex.py"
        p = subprocess.run([sys.executable, str(script), "--tier", "codex_critic", "--prompt", "hi", "--purpose",
                            "review", "--json"], cwd=str(self.project), env=env, capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["status"], "ok")
        p = subprocess.run([sys.executable, str(ROOT / "bin" / "rh"), "call", "codex", "--tier", "codex_coder",
                            "--prompt", "x", "--write"], cwd=str(self.project), env=env, capture_output=True,
                           text=True, timeout=60)
        self.assertEqual(p.returncode, 2)
        self.assertIn("--task", p.stderr)


class AgyBridgeTest(ProjectCase):
    def test_stream_json_transport_and_model_resolution(self):
        self.install_mock("agy", "full")
        meta = bridges.call("agy", "agy_brain", "诊断失败模式", purpose="consult")
        self.assertEqual(meta["status"], "ok", meta)
        self.assertEqual(meta["transport"], "stream-json")
        self.assertEqual(meta["model"], "gemini-4-carbon-medium")
        self.assertEqual(meta["model_resolved_by"], "listing")
        self.assertEqual(meta["thread_id"], "conv-agy-1")
        call = self.mock_calls()[-1]
        argv = call["argv"]
        self.assertIn("--input-format", argv)
        self.assertEqual(argv[argv.index("--effort") + 1], "medium")
        self.assertIn("--sandbox", argv)
        ev = json.loads(call["stdin"])
        self.assertEqual(ev["event"], "user")
        self.assertIn("诊断失败模式", ev["message"]["content"])
        self.assertEqual(read_json(self.project / meta["handoff_dir"] / "response.json")["verdict"], "PROBE")

    def test_glob_fallback_picks_newest_listed_model(self):
        os.environ["MOCK_AGY_MODELS"] = "gemini-4.1-carbon-medium\ngemini-4.2-carbon-medium\ngemini-4.1-neon-high\ngemini-4.2-neon-high"
        self.install_mock("agy", "full")
        meta = bridges.call("agy", "agy_brain", "x")
        self.assertEqual(meta["model"], "gemini-4.2-carbon-medium")
        meta_coder = bridges.call("agy", "agy_coder", "x")
        self.assertEqual(meta_coder["model"], "gemini-4.2-neon-high")
        self.assertEqual(meta_coder["effort"], "high")

    def test_codex_plan_executed_by_agy_coder_with_write_scope(self):
        self.install_mock("agy", "full")
        tid, _ = records.create(self.project, "task", "按 Codex 计划实现模块",
                                {"owner": "agy_coder", "write_scope": ["src/"]})
        self.approve(tid)
        os.environ["MOCK_AGY_MODE"] = "write"
        meta = bridges.call("agy", "agy_coder", "按任务 Spec 实现", purpose="implement",
                            task_id=tid, want_write=True)
        self.assertEqual(meta["status"], "ok", meta)
        self.assertEqual(meta["access"], "workspace-write")
        self.assertIn("src/agy_wrote.py", meta["changed_files"])
        self.assertEqual(meta["scope_violations"], [])
        argv = self.mock_calls()[-1]["argv"]
        self.assertEqual(argv[argv.index("--mode") + 1], "auto")
        self.assertIn("--dangerously-skip-permissions", argv)
        self.assertIn("--sandbox", argv)

    def test_hydrogen_region_fallback_and_transient_eof_retry(self):
        self.install_mock("agy", "full")
        os.environ["MOCK_AGY_MODE"] = "region"
        meta = bridges.call("agy", "agy_worker", "批量整理卡片")
        self.assertEqual(meta["status"], "ok", meta)
        self.assertEqual(meta["fallback_from"], "gemini-4-hydrogen-xhigh")
        self.assertEqual(meta["model"], "gemini-4.1-neon-high")
        self.assertEqual(meta["effort"], "high")
        self.assertIn("自动回退", meta["warning"])

        os.environ["MOCK_AGY_MODE"] = "transient_once"
        os.environ["MOCK_TRANSIENT_FILE"] = str(self.tmp / "transient.once")
        meta2 = bridges.call("agy", "agy_brain", "重试测试")
        self.assertEqual(meta2["status"], "ok", meta2)

    def test_readonly_prefers_agent_profile_then_plan_mode(self):
        self.install_mock("agy", "full")
        bridges.call("agy", "agy_brain", "x")
        argv = self.mock_calls()[-1]["argv"]
        self.assertEqual(argv[argv.index("--mode") + 1], "plan")
        self.assertNotIn("--agent", argv)
        agents = Path(os.environ["RH_AGY_AGENTS_DIR"])
        agents.mkdir(parents=True)
        (agents / "rh-readonly.md").write_text((ROOT / "agents" / "antigravity" / "rh-readonly.md").read_text())
        bridges.call("agy", "agy_brain", "x")
        argv = self.mock_calls()[-1]["argv"]
        self.assertEqual(argv[argv.index("--agent") + 1], "rh-readonly")
        self.assertNotIn("--mode", argv)

    def test_print_json_transport_when_stream_unsupported(self):
        self.install_mock("agy", "print")
        meta = bridges.call("agy", "agy_worker", "整理表格")
        self.assertEqual(meta["status"], "ok", meta)
        self.assertEqual(meta["transport"], "print-json")
        argv = self.mock_calls()[-1]["argv"]
        self.assertIn("-p", argv)
        self.assertIn("hydrogen", meta["model"])
        self.assertNotIn("--sandbox", argv)  # not advertised by this CLI build → not passed

    def test_error_event_and_resume(self):
        self.install_mock("agy", "full")
        first = bridges.call("agy", "agy_brain", "x")
        bridges.call("agy", "agy_brain", "继续", resume=first["id"])
        argv = self.mock_calls()[-1]["argv"]
        self.assertEqual(argv[argv.index("--conversation") + 1], "conv-agy-1")
        os.environ["MOCK_AGY_MODE"] = "error"
        meta = bridges.call("agy", "agy_brain", "x")
        self.assertEqual(meta["status"], "error")
        self.assertIn("quota", meta["error"])

    def test_auth_and_readonly_violation(self):
        self.install_mock("agy", "full")
        os.environ["MOCK_AGY_MODE"] = "auth"
        self.assertEqual(bridges.call("agy", "agy_brain", "x")["status"], "unavailable")
        os.environ["MOCK_AGY_MODE"] = "write"
        meta = bridges.call("agy", "agy_brain", "x")
        self.assertEqual(meta["status"], "scope_violation")
        self.assertIn("src/agy_wrote.py", meta["scope_violations"])

    def test_timeout(self):
        self.install_mock("agy", "full")
        os.environ["MOCK_AGY_MODE"] = "sleep"
        meta = bridges.call("agy", "agy_brain", "x", timeout=1.5)
        self.assertEqual(meta["status"], "timeout")


class McpWrapperTest(ProjectCase):
    def test_initialize_list_and_call(self):
        self.install_mock("codex")
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
                "name": "rh_codex", "arguments": {"tier": "codex_critic", "prompt": "审查", "purpose": "review",
                                                  "project": str(self.project)}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
                "name": "rh_codex", "arguments": {"tier": "codex_coder", "prompt": "写", "write": True,
                                                  "project": str(self.project)}}},
        ]
        p = subprocess.run([sys.executable, str(ROOT / "mcp-servers" / "rh-bridge" / "server.py")],
                           input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True,
                           env=dict(os.environ), timeout=60)
        out = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual([o["id"] for o in out], [1, 2, 3, 4])
        self.assertEqual(out[0]["result"]["serverInfo"]["name"], "rh-bridge")
        self.assertEqual({t["name"] for t in out[1]["result"]["tools"]}, {"rh_agy", "rh_codex", "rh_handoff"})
        self.assertFalse(out[2]["result"]["isError"], out[2])
        self.assertIn("Astra", out[2]["result"]["content"][0]["text"])
        self.assertTrue(out[3]["result"]["isError"])
