"""Research records (OBS / H / I / D / T): markdown + frontmatter, linked by IDs."""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .util import (RHError, as_list, file_lock, next_id, now_iso, read_doc, rel, slugify,
                   write_doc)

ID_RE = re.compile(r"\b(OBS-\d{3,}|EXP-\d{3,}|H\d{3,}|I\d{3,}|D\d{3,}|T\d{3,}|CARD:[A-Za-z0-9._-]+)\b")

KINDS: Dict[str, Dict[str, Any]] = {
    "obs": {
        "dir": "observations", "prefix": "OBS", "sep": "-", "label": "现象",
        "statuses": ["open", "confirmed", "explained", "dismissed"],
        "defaults": {"status": "open", "source_exps": [], "baselines": [], "slice": "", "metric": "",
                     "effect": "", "systematic": False, "confidence": "medium"},
    },
    "hyp": {
        "dir": "hypotheses", "prefix": "H", "sep": "", "label": "假设",
        "statuses": ["open", "testing", "supported", "refuted", "inconclusive", "parked"],
        "defaults": {"status": "open", "statement": "", "motivated_by": [], "assumption_challenged": "",
                     "test_statistic": "", "criteria_support": "", "criteria_refute": "",
                     "probes": [], "next": ""},
    },
    "idea": {
        "dir": "ideas", "prefix": "I", "sep": "", "label": "Idea",
        "statuses": ["draft", "gated", "pursuing", "parked", "abandoned"],
        "defaults": {"status": "draft", "pain": [], "grounded_by": [], "assumption": "", "mechanism": "",
                     "abstraction": "", "why_naive_fails": "", "transferable_insight": "",
                     "nearest_work": [], "verdict": "pending", "equivalent_work": ""},
    },
    "decision": {
        "dir": "decisions", "prefix": "D", "sep": "", "label": "决策",
        "statuses": ["open", "decided", "withdrawn"],
        "defaults": {"status": "open", "question": "", "blocking": True, "options": [],
                     "recommendation": "", "decided_option": "", "decided_by": "", "related": []},
    },
    "task": {
        "dir": "tasks", "prefix": "T", "sep": "", "label": "任务",
        "statuses": ["todo", "approved", "in_progress", "blocked", "review", "done", "cancelled"],
        "defaults": {"status": "todo", "owner": "", "write_scope": [], "locked": {}, "acceptance": [],
                     "related": []},
    },
}

_TEMPLATES = {
    "obs": """
## 现象
{title}

## 证据（实验 / 切片 / 数值）
-

## 是否系统性
- 涉及 Baseline：
- 同向失效？（≥2 个强 Baseline 在同一切片失效才算系统性）

## 可能的解释（只列候选，不下结论）
1.

## 追问（隐含假设）
- 现有方法共享了哪条未言明的假设？
- 能否设计一个统计量直接检验它在当前数据上是否成立？

## 日志
""",
    "hyp": """
## 假设陈述（可证伪）
{title}

## 依据（为什么会这么想）
-

## 被挑战的隐含假设

## 检验方式（先写判据，再做实验，防止事后解释）
- 最便宜的探针（优先：统计量 / Oracle 上界 / 手工规则 / 简单替换）：
- 支持判据：
- 推翻判据：

## 循环记录
| 轮次 | 探针 EXP | 实际结果 | 归因 | 下一步（深化/反转/Pivot/停止） |
|---|---|---|---|---|

## 日志
""",
    "idea": """
## 一句话
{title}

## 痛点（必须引用 OBS / EXP）

## 被打破的隐含假设

## 核心机制（不超过 3 句）

## 去术语化的数学 / 机制抽象

## 为什么直接套用现有方法必然失效

## 可迁移洞察（别的任务 / 模态 / 领域能学到什么）

## 最近工作与本质差异（引用 CARD）

## 最小验证（若尚未有 supported 的 H）

## 风险、反例与失效条件

## 审稿记录（Neon × Astra）

## 日志
""",
    "decision": """
## 需要拍板的问题
{title}

## 背景与证据

## 选项
| 选项 | 代价 | 风险 | 证据 |
|---|---|---|---|

## AI 推荐与理由

## 人类决定
（由 `rh decide resolve` 写入）

## 日志
""",
    "task": """
## 目标
{title}

## 背景与关联（为什么做：引用 H / I / OBS / D）

## 锁定参数（不得修改；改动需新建决策 D）
- 输入分辨率 / 预处理 / 归一化：
- 数据划分：
- 评价协议与指标口径：
- 随机种子：

## 允许修改范围（write_scope）

## 禁止事项
- 不得修改锁定参数、Baseline 原始实现与评测代码，除非本任务明确允许
- 不得删除 checkpoint、数据、experiments/ 下任何记录
- 不得在仓库根目录创建临时文件（用 scratch/）

## 配置与假设差异清单（只读阶段产出；人类确认后才允许写）

## 验收标准

## 产物

## 日志
""",
}


def kind_of(record_id: str) -> str:
    if record_id.startswith("OBS-"):
        return "obs"
    for k, spec in KINDS.items():
        if k != "obs" and re.match(r"^%s\d{3,}$" % spec["prefix"], record_id):
            return k
    raise RHError("not a record id: %r" % record_id)


def record_dir(project: Path, kind: str) -> Path:
    return Path(project) / "research" / KINDS[kind]["dir"]


def find_record(project: Path, record_id: str) -> Path:
    d = record_dir(project, kind_of(record_id))
    if d.is_dir():
        for p in sorted(d.glob("*.md")):
            if p.name == record_id + ".md" or p.name.startswith(record_id + "-"):
                return p
    raise RHError("record %s not found" % record_id)


def create(project: Path, kind: str, title: str, fields: Optional[Dict[str, Any]] = None,
           body: Optional[str] = None) -> Tuple[str, Path]:
    if kind not in KINDS:
        raise RHError("unknown record kind %r" % kind)
    spec = KINDS[kind]
    d = record_dir(project, kind)
    d.mkdir(parents=True, exist_ok=True)
    with file_lock(Path(project) / ".research" / "locks" / ("%s.lock" % kind)):
        rid = next_id(d, spec["prefix"], 3, spec["sep"])
        meta: Dict[str, Any] = {"id": rid, "title": title}
        meta.update(spec["defaults"])
        for k, v in (fields or {}).items():
            if v is not None:
                meta[k] = v
        _check_status(kind, meta.get("status"))
        meta["created"] = now_iso()
        meta["updated"] = meta["created"]
        meta.setdefault("author", os.environ.get("RH_AGENT", "human"))
        text = body if body is not None else _TEMPLATES[kind].format(title=title)
        path = d / ("%s-%s.md" % (rid, slugify(title)))
        write_doc(path, meta, text)
    return rid, path


def _check_status(kind: str, status: Any) -> None:
    if status not in KINDS[kind]["statuses"]:
        raise RHError("invalid status %r for %s (allowed: %s)" % (status, kind, ", ".join(KINDS[kind]["statuses"])))


def load(project: Path, record_id: str) -> Tuple[Dict[str, Any], str, Path]:
    p = find_record(project, record_id)
    meta, body = read_doc(p)
    return meta, body, p


def update(project: Path, record_id: str, fields: Optional[Dict[str, Any]] = None,
           log: Optional[str] = None, add: Optional[Dict[str, List[Any]]] = None) -> Path:
    kind = kind_of(record_id)
    with file_lock(Path(project) / ".research" / "locks" / ("%s.lock" % kind)):
        meta, body, p = load(project, record_id)
        for k, v in (fields or {}).items():
            meta[k] = v
        for k, vals in (add or {}).items():
            cur = as_list(meta.get(k))
            for v in vals:
                if v not in cur:
                    cur.append(v)
            meta[k] = cur
        if "status" in (fields or {}):
            _check_status(kind, meta["status"])
        meta["updated"] = now_iso()
        if log:
            body = append_log(body, log)
        write_doc(p, meta, body)
    return p


def append_log(body: str, entry: str) -> str:
    who = os.environ.get("RH_AGENT", "human")
    line = "- %s [%s] %s" % (now_iso(), who, entry.strip().replace("\n", "\n  "))
    if "## 日志" not in body:
        body = body.rstrip() + "\n\n## 日志\n"
    return body.rstrip("\n") + "\n" + line + "\n"


def list_records(project: Path, kind: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
    d = record_dir(project, kind)
    out = []
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*.md")):
        try:
            meta, _ = read_doc(p)
        except Exception as exc:  # keep listing even if one file is malformed
            meta = {"id": p.stem.split("-")[0], "title": p.stem, "status": "malformed", "error": str(exc)}
        if not meta.get("id"):
            continue
        if status and meta.get("status") != status:
            continue
        meta["_path"] = rel(p, project)
        out.append(meta)
    return out


def refs_in(meta: Dict[str, Any]) -> List[Tuple[str, str]]:
    """(field, referenced_id) pairs found anywhere in a record's metadata."""
    out: List[Tuple[str, str]] = []

    def walk(field: str, v: Any) -> None:
        if isinstance(v, str):
            for m in ID_RE.findall(v):
                out.append((field, m))
        elif isinstance(v, list):
            for x in v:
                walk(field, x)
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(field + "." + str(k), x)

    for k, v in meta.items():
        if k in ("id", "_path"):
            continue
        walk(k, v)
    return out


AGENT_ENV_MARKERS = (
    "RH_AGENT",
    "ANTIGRAVITY_AGENT",
    "ANTIGRAVITY_CONVERSATION_ID",
    "ANTIGRAVITY_TRAJECTORY_ID",
    "CODEX_SANDBOX",
    "CODEX_SANDBOX_NETWORK_DISABLED",
    "CODEX_THREAD_ID",
    "CODEX_CI",
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
)


def require_human(action: str) -> None:
    """Approvals/decisions must come from a person at a terminal (or explicit policy)."""
    if os.environ.get("RH_ALLOW_AGENT_APPROVAL") == "1":
        return
    active_markers = [k for k in AGENT_ENV_MARKERS if os.environ.get(k)]
    if active_markers or not sys.stdin.isatty():
        why = ("检测到 AI Agent 会话环境：%s" % ", ".join(active_markers)) if active_markers else "检测到非交互环境"
        raise RHError(
            "%s 需要人类在独立终端中执行（%s）。如确需由 Agent 执行，"
            "请人类显式设置 RH_ALLOW_AGENT_APPROVAL=1。" % (action, why)
        )


def _journal(project: Path) -> Path:
    return Path(project) / ".research" / "approvals.jsonl"


def journal_approval(project: Path, task_id: str, write_scope: List[Any], note: Optional[str] = None,
                     by: Optional[str] = None, via: str = "cli", client: str = "") -> Dict[str, Any]:
    """Append-only record of a human approval; write access is checked against it, not only frontmatter."""
    import json as _json

    entry = {"task": task_id, "write_scope": [str(x) for x in as_list(write_scope)],
             "by": by or os.environ.get("USER", "human"), "at": now_iso(), "note": note or "", "via": via}
    if client:
        entry["client"] = client[:200]
    _journal_write(project, entry)
    return entry


def _journal_write(project: Path, entry: Dict[str, Any]) -> None:
    import json as _json

    j = _journal(project)
    j.parent.mkdir(parents=True, exist_ok=True)
    with open(j, "a", encoding="utf-8") as fh:
        fh.write(_json.dumps(entry, ensure_ascii=False) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def approve_task(project: Path, task_id: str, note: Optional[str] = None, by: Optional[str] = None,
                 via: str = "cli", client: str = "") -> Dict[str, Any]:
    """Human approval of a task (callers must have established that a human is acting)."""
    meta, _, _ = load(project, task_id)
    scope = as_list(meta.get("write_scope"))
    who = by or os.environ.get("USER", "human")
    update(project, task_id, fields={"status": "approved", "approved_by": who, "approved_at": now_iso(),
                                     "approved_via": via},
           log="人类批准（%s；write_scope=%s）" % (via, ", ".join(str(x) for x in scope)) + ("：" + note if note else ""))
    return journal_approval(project, task_id, scope, note, who, via, client)


def resolve_decision(project: Path, decision_id: str, option: str, note: Optional[str] = None,
                     by: Optional[str] = None, via: str = "cli", client: str = "") -> Dict[str, Any]:
    """Human decision (callers must have established that a human is acting)."""
    option = (option or "").strip()
    if not option:
        raise RHError("decision needs an option")
    meta, _, _ = load(project, decision_id)
    if meta.get("status") != "open":
        raise RHError("%s is %s, not open" % (decision_id, meta.get("status")))
    who = by or os.environ.get("USER", "human")
    update(project, decision_id, fields={"status": "decided", "decided_option": option, "decided_by": who,
                                         "decided_at": now_iso(), "decided_via": via},
           log="人类决定（%s）：%s%s" % (via, option, ("；" + note) if note else ""))
    entry = {"decision": decision_id, "option": option, "by": who, "at": now_iso(), "note": note or "", "via": via}
    if client:
        entry["client"] = client[:200]
    _journal_write(project, entry)
    return entry


def approved_scope(project: Path, task_id: str) -> Optional[List[str]]:
    """write_scope of the latest journaled human approval of task_id, or None if never approved."""
    import json as _json

    j = _journal(project)
    found: Optional[List[str]] = None
    if not j.is_file():
        return None
    for line in j.read_text(encoding="utf-8").splitlines():
        try:
            e = _json.loads(line)
        except ValueError:
            continue
        if e.get("task") == task_id:
            found = list(e.get("write_scope") or [])
    return found
