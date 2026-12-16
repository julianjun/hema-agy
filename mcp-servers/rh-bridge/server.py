#!/usr/bin/env python3
"""Optional thin MCP (stdio, newline-delimited JSON-RPC) wrapper over `rh call`.

The CLI scripts are the primary interface; this server exists only for hosts that
prefer MCP tools (e.g. Claude Code). It never uses `codex mcp-server` (removed in
codex-cli 0.154.0) — every call goes through rh.bridges.call(), so the same
Read-Only First policy, handoff records and scope checks apply.

Register (Claude Code):  claude mcp add rh-bridge -- python3 /path/to/repo/mcp-servers/rh-bridge/server.py
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rh import __version__  # noqa: E402
from rh import bridges  # noqa: E402
from rh.util import RHError, read_json  # noqa: E402

_CALL_PROPS = {
    "tier": {"type": "string", "description": "agy_brain | agy_coder | agy_worker (for rh_agy); codex_critic | codex_coder (for rh_codex)"},
    "prompt": {"type": "string", "description": "What to ask. Point to files instead of pasting them."},
    "purpose": {"type": "string", "description": "consult|plan|review|audit|debug|repro|implement|summarize. audit/debug/repro/review are always read-only."},
    "files": {"type": "array", "items": {"type": "string"}, "description": "Context files relative to the project root."},
    "task": {"type": "string", "description": "Task id (T00x). Required for write access; the task must be approved by a human."},
    "write": {"type": "boolean", "description": "Request workspace-write (needs an approved task with write_scope)."},
    "resume": {"type": "string", "description": "Handoff id to continue (same tier)."},
    "project": {"type": "string", "description": "Project root (defaults to RH_PROJECT or the server cwd)."},
    "timeout": {"type": "number"},
}

TOOLS = [
    {"name": "rh_agy", "description": "Ask Antigravity (Carbon brain / Neon coder / Hydrogen worker) via `agy`, recorded under .research/handoffs/.",
     "inputSchema": {"type": "object", "properties": _CALL_PROPS, "required": ["tier", "prompt"]}},
    {"name": "rh_codex", "description": "Ask Codex (Astra critic / Sol coder) via `codex exec`, recorded under .research/handoffs/.",
     "inputSchema": {"type": "object", "properties": _CALL_PROPS, "required": ["tier", "prompt"]}},
    {"name": "rh_handoff", "description": "Read a recorded handoff (meta + response).",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}, "project": {"type": "string"}}, "required": ["id"]}},
]


def _send(msg: dict) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _text_result(rid, text: str, is_error: bool = False, structured=None) -> dict:
    res = {"content": [{"type": "text", "text": text}], "isError": is_error}
    if structured is not None:
        res["structuredContent"] = structured
    return {"jsonrpc": "2.0", "id": rid, "result": res}


def _project(args: dict) -> Path:
    return Path(args.get("project") or os.environ.get("RH_PROJECT") or os.getcwd())


def handle_call(rid, name: str, args: dict) -> dict:
    if name in ("rh_agy", "rh_codex"):
        cli = "agy" if name == "rh_agy" else "codex"
        try:
            meta = bridges.call(cli, args["tier"], args["prompt"], project=_project(args),
                                purpose=args.get("purpose", "consult"), files=args.get("files") or [],
                                task_id=args.get("task"), want_write=bool(args.get("write")),
                                resume=args.get("resume"), timeout=args.get("timeout"), caller="mcp")
        except (RHError, KeyError) as exc:
            return _text_result(rid, "error: %s" % exc, True)
        proj = _project(args)
        resp = (proj / meta["handoff_dir"] / "response.md")
        body = resp.read_text(encoding="utf-8") if resp.is_file() else ""
        head = "[handoff %s] %s status=%s threadId=%s" % (meta["id"], meta["tier"], meta["status"], meta.get("thread_id"))
        if meta.get("scope_violations"):
            head += "\nscope_violations: %s" % ", ".join(meta["scope_violations"])
        return _text_result(rid, head + "\n\n" + body, meta["status"] not in ("ok",), meta)
    if name == "rh_handoff":
        d = _project(args) / ".research" / "handoffs" / str(args.get("id", ""))
        if not (d / "meta.json").is_file() or ".." in str(args.get("id", "")):
            return _text_result(rid, "unknown handoff", True)
        meta = read_json(d / "meta.json", {})
        resp = (d / "response.md").read_text(encoding="utf-8") if (d / "response.md").is_file() else ""
        return _text_result(rid, json.dumps(meta, ensure_ascii=False, indent=2) + "\n\n" + resp, False, meta)
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "unknown tool %s" % name}}


def handle(msg: dict):
    method, rid, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
    if rid is None:
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": params.get("protocolVersion") or "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "rh-bridge", "version": __version__}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        return handle_call(rid, params.get("name"), params.get("arguments") or {})
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found: %s" % method}}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            _send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            continue
        try:
            out = handle(msg)
        except Exception as exc:  # keep the server alive
            traceback.print_exc(file=sys.stderr)
            out = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(exc)}}
        if out is not None:
            _send(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
