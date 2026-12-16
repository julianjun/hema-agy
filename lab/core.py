"""Paths, small file helpers, Markdown front matter and the human-only guard.

Everything here is standard library and works on Python 3.9+.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOL_ROOT = Path(__file__).resolve().parent.parent


class LabError(Exception):
    """A problem the person (or the assistant) can fix; printed without a traceback."""


# ── project paths ────────────────────────────────────────────────────────────

def find_root(start: Optional[Path] = None) -> Path:
    env = os.environ.get("LAB_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    cur = Path(start or Path.cwd()).resolve()
    for p in [cur] + list(cur.parents):
        if (p / "lab.json").is_file() and (p / "research").is_dir():
            return p
    for p in [cur] + list(cur.parents):
        if (p / "lab.json").is_file():
            return p
    raise LabError("这里不是课题目录（没找到 lab.json）。先 cd 到仓库根目录，或运行 `lab init`。")


class P:
    """All well-known locations of one project."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.research = self.root / "research"
        self.rounds = self.research / "rounds"
        self.trash = self.research / "trash"
        self.datasets = self.research / "datasets"
        self.ideas = self.research / "ideas"
        self.brief = self.research / "BRIEF.md"
        self.lines = self.research / "lines.jsonl"
        self.lines_md = self.research / "LINES.md"
        self.leads = self.research / "leads"
        self.verdicts = self.datasets / "_verdicts.json"
        self.index = self.research / "INDEX.md"
        self.runs = self.root / "runs"
        self.local = self.root / ".lab"
        self.calls = self.local / "calls"
        self.recall = self.local / "recall"
        self.config = self.root / "lab.json"

    def round_dir(self, rid: str, include_trash: bool = False) -> Path:
        rid = norm_round(rid)
        d = self.rounds / rid
        if d.is_dir():
            return d
        if include_trash and (self.trash / rid).is_dir():
            return self.trash / rid
        raise LabError("没有这一轮：%s（`lab status` 看现有的轮次）" % rid)


def project(start: Optional[Path] = None) -> P:
    return P(find_root(start))


def norm_round(rid: str) -> str:
    m = re.fullmatch(r"[Rr]?0*(\d+)", str(rid).strip())
    if not m:
        raise LabError("轮次编号写成 R3 或 R003：%r" % rid)
    return "R%03d" % int(m.group(1))


def norm_item(x: str, prefix: str) -> str:
    m = re.fullmatch(r"%s?0*(\d+)" % prefix, str(x).strip(), re.I)
    if not m:
        raise LabError("编号写成 %s1 这样：%r" % (prefix, x))
    return "%s%d" % (prefix, int(m.group(1)))


# ── config ──────────────────────────────────────────────────────────────────

DEFAULT_CONFIG: Dict[str, Any] = {
    "gemini": {
        "bin": "agy",
        "plan": {"models": ["*neon*high*", "*neon*"], "effort": "high"},
        "default": {"models": ["*neon*medium*", "*neon*"], "effort": "medium"},
        "forbidden_models": ["carbon"],
        "calls_from_codex_per_round": 2,
        "transport": "auto",        # auto | stream-json | print-json  (lab doctor --live 会告诉你哪种能用)
        "readonly_args": None,      # None = 自动（有 --mode 就加 --mode plan）；也可写成 ["--mode", "plan"] 或 []
        "timeout_sec": 1800,
    },
    "codex": {
        "bin": "codex",
        "default": {"models": ["*astra*"], "effort": "high"},
        "search": {"models": ["*sol*"], "effort": "high"},
        "search_args": ["-c", "web_search=\"live\""],
        "timeout_sec": 3600,
    },
    "rounds": {"max_experiments": 4, "max_blocking_objections": 3},
    "sync": {"max_files": 5000, "max_bytes": 100000000, "warn_ratio": 0.8,
             "max_file_bytes": 5000000, "remote": "origin"},
    "dashboard": {"port": 8765},
}


def _merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_config(p: P) -> Dict[str, Any]:
    over = read_json(p.config, {}) or {}
    return _merge(DEFAULT_CONFIG, over)


# ── files ───────────────────────────────────────────────────────────────────

def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M")


def stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def atomic_write(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_text(path: Path, default: str = "") -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return default


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, data: Any) -> None:
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    out = []
    for line in read_text(path).splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    atomic_write(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


# ── Markdown with a small front matter block ────────────────────────────────

def split_front(text: str) -> Tuple[Dict[str, str], str]:
    """`---\\nkey: value\\n---\\nbody` → ({key: value}, body). Flat keys only."""
    if not text.startswith("---"):
        return {}, text
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*\n?", text, re.S)
    if not m:
        return {}, text
    meta: Dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, text[m.end():]


def join_front(meta: Dict[str, Any], body: str) -> str:
    if not meta:
        return body
    lines = ["---"] + ["%s: %s" % (k, v) for k, v in meta.items() if v not in (None, "")] + ["---", ""]
    return "\n".join(lines) + body.lstrip("\n")


def read_md(path: Path) -> Tuple[Dict[str, str], str]:
    return split_front(read_text(path))


def sections(body: str, pattern: str) -> List[Tuple[str, str, str]]:
    """Split on `## <ID> · title` headings whose ID matches `pattern` (e.g. r"E\\d+").

    Returns [(id, title, section_text)] in order.  The section text excludes the heading.
    """
    head = re.compile(r"^##[ \t]+(%s)\b[ \t]*[·.:：、\-—]*[ \t]*(.*)$" % pattern, re.M)
    hits = list(head.finditer(body))
    out = []
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(body)
        nxt = re.search(r"^##[ \t]+(?!%s\b)" % pattern, body[m.end():end], re.M)
        if nxt:
            end = m.end() + nxt.start()
        out.append((m.group(1).upper(), m.group(2).strip(), body[m.end():end].strip("\n")))
    return out


def named_section(body: str, title_regex: str) -> str:
    """Text under a `## heading` whose title matches title_regex (until the next ## heading)."""
    m = re.search(r"^##\s+(?:%s)[^\n]*\n" % title_regex, body, re.M)
    if not m:
        return ""
    rest = body[m.end():]
    n = re.search(r"^##\s", rest, re.M)
    return (rest[:n.start()] if n else rest).strip()


FIELD_RE = re.compile(r"^\s*[-*]\s*\*\*(.+?)\*\*\s*[:：]?\s*(.*)$")


def fields(text: str) -> Dict[str, str]:
    """Parse `- **label**：value` lines; continuation lines are appended to the last value."""
    out: Dict[str, str] = {}
    last = None
    for line in text.splitlines():
        m = FIELD_RE.match(line)
        if m:
            last = m.group(1).strip().rstrip("：:")
            out[last] = m.group(2).strip()
        elif last and line.strip() and (line.startswith("  ") or line.startswith("\t")):
            out[last] = (out[last] + "\n" + line.strip()).strip()
        elif line.strip().startswith("#"):
            last = None
    return out


# ── who is typing? ──────────────────────────────────────────────────────────

AGENT_ENV_PREFIXES = ("LAB_AGENT", "CODEX_SANDBOX", "CODEX_THREAD", "CODEX_CI", "ANTIGRAVITY_", "AGY_", "GEMINI_CLI")
AGENT_PROGRAMS = ("codex", "agy")   # the two assistant CLIs, matched on the program name of parent processes


def _agent_ancestor() -> str:
    """Name of an assistant CLI among this process's ancestors (Linux /proc), or "".

    Env markers can be missing (and an assistant may run commands in a pseudo-terminal), so we
    also look up the process tree: `lab approve` typed by Codex has `codex` above it.  Only the
    program names of the CLIs count, so an IDE server or tmux in between does not trigger it."""
    if os.environ.get("LAB_NO_ANCESTOR_CHECK") == "1":
        return ""
    pid = os.getppid()
    for _ in range(40):
        if pid <= 1:
            return ""
        try:
            raw = Path("/proc/%d/cmdline" % pid).read_bytes()
            stat = Path("/proc/%d/stat" % pid).read_text()
        except OSError:
            return ""
        for arg in [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a][:2]:
            stem = re.split(r"[.\-_]", os.path.basename(arg).lower())[0]
            if stem in AGENT_PROGRAMS:
                return stem
        try:
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (IndexError, ValueError):
            return ""
    return ""


def running_under_agent() -> bool:
    for key in os.environ:
        if any(key.startswith(p) for p in AGENT_ENV_PREFIXES):
            return True
    return bool(_agent_ancestor())


def require_human(action: str, assume_yes: bool = False) -> None:
    """Approvals, picking lines and binning rounds belong to the researcher.

    Assistants run commands without a terminal (or inside our bridges, which set
    LAB_AGENT). Those are refused here; the dashboard is the other human door.
    """
    if running_under_agent() or not sys.stdin.isatty():
        raise LabError("「%s」只能由研究员本人做：请在看板上点，或在你自己的终端里运行。"
                       "助手不能代办，也不要尝试绕过。" % action)
    if assume_yes:
        return
    try:
        ans = input("%s —— 确认吗？输入 y 回车：" % action).strip().lower()
    except EOFError:
        ans = ""
    if ans not in ("y", "yes", "是", "好"):
        raise LabError("已取消。")


def short(text: str, n: int = 80) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"
