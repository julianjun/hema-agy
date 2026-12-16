"""Antigravity CLI (`agy`) transport.

Two transports, chosen by capability probing of `agy --help` (cached):
  * stream-json (preferred): prompt as one NDJSON line on stdin, events on stdout
    ({"event":"init"|"result"|"error", ...}) — no argv length limit.
  * print-json: `agy -p <prompt> --output-format json`; prompts larger than the
    argv-safe limit are replaced by a pointer to request.md in the handoff dir.
Read-only: `--agent rh-readonly` when installed AND recognised by `agy agents`
(fallback `--mode plan`), plus `--sandbox` when available.
Workspace-write (for approved tasks): `--mode auto --dangerously-skip-permissions`
(or custom `clis.agy.write_args` in models.yaml), still bounded by `--sandbox` and
post-run write_scope verification.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..config import CACHE_DIR, resolve_cli_bin

ARGV_SAFE = 100 * 1024
FLAGS = ("--input-format", "--output-format", "--mode", "--agent", "--sandbox", "--effort", "--add-dir",
         "--print-timeout", "--conversation", "--resume", "--disable-slash-commands", "--model", "--log-file",
         "--dangerously-skip-permissions")


def help_text(binary: str, timeout: int = 20) -> str:
    exe = resolve_cli_bin(binary) or binary
    try:
        st = os.stat(exe)
        key = hashlib.sha1(("%s:%s:%s" % (exe, st.st_mtime, st.st_size)).encode()).hexdigest()[:12]
    except OSError:
        key = None
    cache = CACHE_DIR / ("agy_help_%s.txt" % key) if key else None
    if cache and cache.is_file():
        return cache.read_text(encoding="utf-8", errors="replace")
    try:
        p = subprocess.run([exe, "--help"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout, text=True)
        text = p.stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if cache and text:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            cache.write_text(text, encoding="utf-8")
        except OSError:
            pass
    return text


def capabilities(binary: str) -> Dict[str, bool]:
    text = help_text(binary)
    caps = {f: (f in text) for f in FLAGS}
    caps["_help_available"] = bool(text)
    caps["_has_agents_cmd"] = bool(re.search(r"^\s+agents\b", text, re.M))
    return caps


def readonly_agent_installed(name: str, binary: Optional[str] = None) -> bool:
    base = Path(os.environ.get("RH_AGY_AGENTS_DIR", str(Path.home() / ".gemini" / "config" / "agents")))
    if not (base / ("%s.md" % name)).is_file():
        return False
    if not binary:
        return True
    caps = capabilities(binary)
    if not caps.get("_has_agents_cmd"):
        return True
    exe = resolve_cli_bin(binary) or binary
    try:
        p = subprocess.run([exe, "agents"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, timeout=10, text=True)
    except (OSError, subprocess.TimeoutExpired):
        return False
    listed = (p.stdout or "").strip()
    return bool(listed and re.search(r"\b%s\b" % re.escape(name), listed))


def build(settings: Dict[str, Any], prompt: str, access: str, request_path: Path,
          add_dirs: List[str], resume_id: Optional[str]) -> Tuple[List[str], Optional[str], str]:
    cfg = settings["cli_cfg"]
    binary = settings["bin"]
    caps = capabilities(binary)
    known = caps["_help_available"]
    has = (lambda f: caps.get(f, False)) if known else (lambda f: True)  # unknown help → assume documented flags
    transport = cfg.get("transport", "auto")
    if transport == "auto":
        transport = "stream-json" if (known and caps.get("--input-format")) else "print-json"
    argv: List[str] = [binary]
    stdin_text: Optional[str] = None
    if transport == "stream-json":
        argv += ["--input-format", "stream-json", "--output-format", "stream-json"]
        stdin_text = json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"
    else:
        p = prompt if len(prompt.encode("utf-8")) <= ARGV_SAFE else (
            "请先完整阅读文件 %s（这是本次请求的全部内容），然后严格按其中要求作答。" % request_path.resolve())
        argv += ["-p", p, "--output-format", "json"]
    argv += ["--model", settings["model"]]
    if has("--effort"):
        argv += ["--effort", settings["effort"]]
    if access == "read-only":
        extra = cfg.get("readonly_args")
        if extra:
            argv += list(extra)
        else:
            agent = cfg.get("readonly_agent")
            if agent and has("--agent") and readonly_agent_installed(agent, binary):
                argv += ["--agent", agent]
            elif has("--mode"):
                argv += ["--mode", "plan"]
    else:
        extra_w = cfg.get("write_args")
        if extra_w:
            argv += list(extra_w)
        else:
            if has("--mode"):
                argv += ["--mode", "auto"]
            if has("--dangerously-skip-permissions"):
                argv.append("--dangerously-skip-permissions")
    if has("--sandbox"):
        argv.append("--sandbox")
    if known and caps.get("--disable-slash-commands"):
        argv.append("--disable-slash-commands")
    if known and caps.get("--print-timeout"):
        argv += ["--print-timeout", "%ds" % int(settings["timeout_sec"])]
    for d in add_dirs:
        if has("--add-dir"):
            argv += ["--add-dir", d]
    if resume_id:
        if not known or caps.get("--conversation"):
            argv += ["--conversation", resume_id]
        elif caps.get("--resume"):
            argv += ["--resume", resume_id]
    return argv, stdin_text, transport


def _first(d: Any, *keys: str) -> Any:
    if not isinstance(d, dict):
        return None
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    return None


def parse(transport: str, lines: List[str], returncode: Optional[int], stderr: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"response": None, "thread_id": None, "model_reported": None, "error": None}
    if transport == "stream-json":
        failed = False
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            et = ev.get("event") or ev.get("type")
            if et == "init":
                out["thread_id"] = ev.get("conversation_id") or out["thread_id"]
                out["model_reported"] = (ev.get("init") or {}).get("model") or out["model_reported"]
            elif et == "result":
                r = ev.get("result") or {}
                out["thread_id"] = r.get("conversation_id") or out["thread_id"]
                if r.get("status") not in (None, "SUCCESS") or r.get("error"):
                    failed = True
                    out["error"] = str(r.get("error") or "agy turn status: %s" % r.get("status"))
                else:
                    out["response"] = r.get("response")
            elif et == "error":
                failed = True
                out["error"] = str(ev.get("error") or ev.get("message") or "agy error")
        if failed:
            out["response"] = None
    else:
        text = "\n".join(lines).strip()
        data = None
        try:
            data = json.loads(text) if text else None
        except ValueError:
            data = None
        if isinstance(data, dict):
            res = data.get("result")
            out["response"] = _first(data, "response", "text", "output", "content") or (
                _first(res, "response", "text") if isinstance(res, dict) else (res if isinstance(res, str) else None))
            out["thread_id"] = _first(data, "conversation_id", "conversationId", "session_id", "sessionId") or (
                _first(res, "conversation_id") if isinstance(res, dict) else None)
            out["model_reported"] = _first(data, "model") or _first(data.get("stats") or {}, "model")
            err = _first(data, "error") or (_first(res, "error") if isinstance(res, dict) else None)
            if err:
                out["error"] = str(err)
                out["response"] = None
        elif text and returncode == 0:
            out["response"] = text
    if not out["response"] and not out["error"]:
        tail = (stderr or "").strip()[-1500:]
        out["error"] = "agy exited with %s and produced no answer%s" % (returncode, (": " + tail) if tail else "")
    return out


AUTH_PAT = re.compile(r"not (logged|signed) in|authenticat|login required|unauthori[sz]ed|\b401\b|sign in", re.I)
MODEL_PAT = re.compile(r"(unknown|unsupported|invalid|not found|unavailable).{0,40}model|model.{0,40}(not found|unknown|unsupported|unavailable|invalid)", re.I)
TRANSIENT_PAT = re.compile(r"Eligibility check failed.*EOF|connection reset by peer|TLS handshake timeout", re.I)
REGION_PAT = re.compile(r"User location is not supported|FAILED_PRECONDITION.*location", re.I)
