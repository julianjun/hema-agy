"""Codex CLI transport over `codex exec --json` (never `codex mcp-server`, removed in 0.154.0)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def version(binary: str, timeout: int = 20) -> Optional[str]:
    try:
        p = subprocess.run([binary, "--version"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout, text=True)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"(\d+\.\d+\.\d+)", p.stdout or "")
    return m.group(1) if m else None


def version_tuple(v: Optional[str]) -> Tuple[int, ...]:
    if not v:
        return ()
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def toml_str(s: str) -> str:
    return json.dumps(s)


def build(settings: Dict[str, Any], access: str, cwd: Path, last_msg_path: Path,
          resume_id: Optional[str], add_dirs: List[str]) -> List[str]:
    argv = [settings["bin"], "exec"]
    if resume_id:
        argv += ["resume", resume_id]
    argv += ["--json", "--skip-git-repo-check"]
    if resume_id:
        # `exec resume` has no --sandbox/--cd: re-assert the sandbox through config so a resumed
        # thread can never silently fall back to a writable default.
        argv += ["-c", "sandbox_mode=%s" % toml_str(access)]
    else:
        argv += ["--cd", str(cwd), "--sandbox", access]
        for d in add_dirs:
            argv += ["--add-dir", d]
    argv += ["-m", settings["model"], "-c", "model_reasoning_effort=%s" % toml_str(settings["effort"]),
             "--output-last-message", str(last_msg_path), "-"]
    return argv


def parse(lines: List[str], returncode: Optional[int], stderr: str, last_msg_path: Path) -> Dict[str, Any]:
    out: Dict[str, Any] = {"response": None, "thread_id": None, "model_reported": None, "error": None, "usage": None}
    completed = failed = False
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
        et = ev.get("type", "")
        if et == "thread.started":
            out["thread_id"] = ev.get("thread_id") or out["thread_id"]
        elif et == "item.completed":
            item = ev.get("item") or {}
            if item.get("type") in ("agent_message", "assistant_message"):
                out["response"] = item.get("text") or out["response"]
        elif et == "turn.completed":
            completed = True
            out["usage"] = ev.get("usage")
        elif et == "turn.failed":
            failed = True
            out["error"] = ((ev.get("error") or {}).get("message")) or "turn failed"
        elif et == "error" and not failed:
            out["error"] = ev.get("message") or out["error"]
        if ev.get("model") and not out["model_reported"]:
            out["model_reported"] = ev.get("model")
    try:
        last = last_msg_path.read_text(encoding="utf-8")
        if last.strip():
            out["response"] = last
    except OSError:
        pass
    if failed:
        out["response"] = None
    elif completed or (out["response"] and returncode == 0):
        out["error"] = None
    elif not out["error"]:
        tail = (stderr or "").strip()[-1500:]
        out["error"] = "codex exec exited with %s before completing the turn%s" % (returncode, (": " + tail) if tail else "")
    if out["error"]:
        out["response"] = None
    return out


AUTH_PAT = re.compile(r"not logged in|please (log|sign) in|codex login|unauthori[sz]ed|\b401\b|invalid api key|authentication", re.I)
MODEL_PAT = re.compile(r"model.{0,60}(not found|does not exist|unsupported|not supported|unknown|not available)|unknown model", re.I)
