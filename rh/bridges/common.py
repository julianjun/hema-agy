"""Handoff contract + subprocess runner shared by the agy and codex bridges."""
from __future__ import annotations

import json
import os
import random
import re
import signal
import string
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..util import RHError, linked_source, now_iso, rel, sha256_file, write_json, atomic_write

READONLY_PURPOSES = {"audit", "debug", "repro", "review", "diagnose", "critique"}
ALWAYS_WRITABLE = ("experiments/", "scratch/", ".research/")
RAW_EVENTS_CAP = 20 * 1024 * 1024

# exit codes of `rh call`
EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_UNAVAILABLE, EXIT_SCOPE, EXIT_TIMEOUT = 0, 1, 2, 3, 4, 5


def new_handoff_dir(project: Path, tier: str) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    suffix = "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(4))
    d = Path(project) / ".research" / "handoffs" / ("%s-%s-%s" % (stamp, tier, suffix))
    d.mkdir(parents=True, exist_ok=False)
    return d


def context_manifest(project: Path, files: List[str], task: Optional[str], purpose: str,
                     caller: str, tier: str) -> Dict[str, Any]:
    entries = []
    for f in files:
        p = (Path(project) / f) if not os.path.isabs(f) else Path(f)
        if not p.exists():
            raise RHError("context file not found: %s" % f)
        entries.append({
            "path": rel(p, project),
            "size": p.stat().st_size if p.is_file() else None,
            "sha256": sha256_file(p) if p.is_file() else None,
            "type": "dir" if p.is_dir() else "file",
        })
    return {"created": now_iso(), "caller": caller, "callee_tier": tier, "purpose": purpose,
            "task": task, "files": entries}


def extract_json_block(text: str) -> Optional[Any]:
    blocks = re.findall(r"```json\s*\n(.*?)\n```", text or "", re.S)
    for b in reversed(blocks):
        try:
            return json.loads(b)
        except ValueError:
            continue
    return None


class RunResult:
    def __init__(self) -> None:
        self.returncode: Optional[int] = None
        self.stdout_lines: List[str] = []
        self.stderr = ""
        self.timed_out = False
        self.not_found = False
        self.duration = 0.0


def run_process(argv: List[str], cwd: Path, stdin_text: Optional[str], timeout: float,
                env: Optional[Dict[str, str]] = None, raw_path: Optional[Path] = None) -> RunResult:
    res = RunResult()
    t0 = time.monotonic()
    try:
        proc = subprocess.Popen(argv, cwd=str(cwd), env=env, stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=(os.name == "posix"))
    except FileNotFoundError:
        res.not_found = True
        return res
    except OSError as exc:
        res.stderr = str(exc)
        res.returncode = 127
        return res

    raw_fh = open(raw_path, "wb") if raw_path else None
    written = [0]
    err_chunks: List[bytes] = []

    def pump_out() -> None:
        assert proc.stdout is not None
        for line in iter(proc.stdout.readline, b""):
            res.stdout_lines.append(line.decode("utf-8", errors="replace").rstrip("\n"))
            if raw_fh and written[0] < RAW_EVENTS_CAP:
                raw_fh.write(line)
                written[0] += len(line)

    def pump_err() -> None:
        assert proc.stderr is not None
        for chunk in iter(proc.stderr.readline, b""):
            if sum(len(c) for c in err_chunks) < 1024 * 1024:
                err_chunks.append(chunk)

    def feed() -> None:
        assert proc.stdin is not None
        try:
            proc.stdin.write((stdin_text or "").encode("utf-8"))
        except (BrokenPipeError, OSError):
            pass
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

    threads = [threading.Thread(target=pump_out, daemon=True), threading.Thread(target=pump_err, daemon=True)]
    if stdin_text is not None:
        threads.append(threading.Thread(target=feed, daemon=True))
    for t in threads:
        t.start()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        res.timed_out = True
        _kill_group(proc, signal.SIGTERM)
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            _kill_group(proc, signal.SIGKILL)
            proc.wait()
    for t in threads:
        t.join(timeout=5)
    for fh in (proc.stdout, proc.stderr):
        try:
            if fh:
                fh.close()
        except OSError:
            pass
    if raw_fh:
        raw_fh.close()
    res.returncode = proc.returncode
    res.stderr = b"".join(err_chunks).decode("utf-8", errors="replace")
    res.duration = round(time.monotonic() - t0, 2)
    return res


def _kill_group(proc: subprocess.Popen, sig: int) -> None:
    try:
        if os.name == "posix":
            os.killpg(proc.pid, sig)
        else:  # pragma: no cover
            proc.kill()
    except (ProcessLookupError, PermissionError):
        pass


# ─── write-scope verification ─────────────────────────────────────────────

def _git_dirty(project: Path) -> Optional[Dict[str, Optional[str]]]:
    if not (Path(project) / ".git").exists():
        return None
    try:
        out = subprocess.run(["git", "-C", str(project), "status", "--porcelain=v1", "-uall", "-z"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    files: Dict[str, Optional[str]] = {}
    parts = out.decode("utf-8", "replace").split("\0")
    i = 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        code, path = entry[:2], entry[3:]
        if code[0] in "RC":  # rename/copy: next field is the source path
            i += 1
        p = Path(project) / path
        files[path] = sha256_file(p) if p.is_file() else "<deleted>"
    return files


def _mtime_snapshot(project: Path, limit: int = 20000) -> Dict[str, float]:
    snap: Dict[str, float] = {}
    skip = {".git", "data", "checkpoints", "node_modules", "__pycache__", ".venv", "venv", ".research"}
    # Check versioned code before the walk budget is spent on local artifacts.
    sources = [project / n for n in ("src", "scripts", "configs", "misc")
               if linked_source(project, project / n)]
    for root, dirs, files in (row for start in [*sources, project] for row in os.walk(start)):
        dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            p = Path(root) / f
            try:
                snap[rel(p, project)] = p.stat().st_mtime
            except OSError:
                continue
            if len(snap) >= limit:
                return snap
    return snap


def snapshot(project: Path) -> Tuple[str, Any]:
    g = _git_dirty(project)
    if g is not None:
        return "git", g
    return "mtime", _mtime_snapshot(project)


def changed_files(project: Path, before: Tuple[str, Any]) -> List[str]:
    kind, data = before
    if kind == "git":
        after = _git_dirty(project) or {}
        changed = [p for p, h in after.items() if data.get(p, "<clean>") != h]
        changed += [p for p in data if p not in after]  # reverted to clean = also a change
        return sorted(set(changed))
    after_m = _mtime_snapshot(project)
    changed = [p for p, m in after_m.items() if data.get(p) != m]
    changed += [p for p in data if p not in after_m]
    return sorted(set(changed))


def scope_violations(changed: List[str], write_scope: List[str], task_file: Optional[str]) -> List[str]:
    allowed = [s.rstrip("/") for s in write_scope if s]
    out = []
    for f in changed:
        if f.startswith(ALWAYS_WRITABLE) or (task_file and f == task_file):
            continue
        if any(f == a or f.startswith(a + "/") for a in allowed):
            continue
        out.append(f)
    return out


def write_handoff_files(d: Path, request: str, manifest: Dict[str, Any]) -> None:
    atomic_write(d / "request.md", request)
    write_json(d / "context_manifest.json", manifest)
