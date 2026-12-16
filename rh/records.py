"""Research records (OBS / H / I / D / T): markdown + frontmatter, linked by IDs."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .util import (RHError, as_list, file_lock, next_id, now_iso, read_doc, rel, slugify,
                   write_doc, write_json)

ID_RE = re.compile(r"(?<![a-zA-Z0-9_])(Q\d{3,}|OBS-\d{3,}|EXP-\d{3,}|PAIN-\d{3,}|F\d{3,}|H\d{3,}|I\d{3,}|D\d{3,}|T\d{3,}|CARD:[A-Za-z0-9._-]+)(?![a-zA-Z0-9_])")

KINDS: Dict[str, Dict[str, Any]] = {
    "why": {
        "dir": "questions", "prefix": "Q", "sep": "", "label": "追问",
        "statuses": ["candidate", "exploring", "answered", "parked"],
        "defaults": {"status": "candidate", "sources": [], "parent": "", "route": "anomaly",
                     "expected": "", "observed": "", "explanation": "", "rival": "", "test": "",
                     "cost": "", "answer": "", "next": ""},
    },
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
    # Research funnel (docs/DESIGN_SOUL.md): a finding is what an experiment showed that we did not
    # expect; it never carries a next step. A pain is a finding promoted for the four-criteria test.
    "finding": {
        "dir": "findings", "prefix": "F", "sep": "", "label": "发现",
        "statuses": ["open", "confirmed", "refuted", "superseded"],
        "defaults": {"status": "open", "plain": "", "exps": [], "expected": "", "observed": "", "surprise": "",
                     "lens": "", "magnitude": "", "replicated": "", "origin": "exp", "confidence": "medium",
                     "salience": "normal", "salience_reason": "", "related": []},
    },
    "pain": {
        "dir": "pains", "prefix": "PAIN", "sep": "-", "label": "痛点",
        "statuses": ["collecting", "ready", "dropped"],
        "defaults": {"status": "collecting", "verdict": "pending", "plain": "", "from_findings": [],
                     "verified_by": [], "replicated": "", "scenario": "", "magnitude": "", "harm_sources": [],
                     "naive_fixes": [], "prior_work": [], "abstraction": "", "origin": "exp"},
    },
    "task": {
        "dir": "tasks", "prefix": "T", "sep": "", "label": "任务",
        "statuses": ["todo", "approved", "in_progress", "blocked", "review", "done", "cancelled"],
        "defaults": {"status": "todo", "owner": "", "write_scope": [], "locked": {}, "acceptance": [],
                     "related": []},
    },
}

_TEMPLATES = {
    "why": """
## {title}

## 选这条会改变什么判断
- 来源、预期、观察、两个解释与区分办法见文首字段。候选未经人类选择。

## 复查与边界
- 对照与反例、不能排除的混杂、何时停止。保留没走的路与理由。

## 日志
""",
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
    "finding": """
## 一句话（给研究员看的人话）
{title}

## 预期 vs 实际
- 跑之前的预期、实际观察、偏差大小见文首字段（expected / observed / surprise / magnitude）。

## 证据
- 实验、切片、数值、图表位置。是否在第二个 baseline 或数据集上复现。

## 还不能排除的解释
- 只列解释，不写下一步。下一步由研究员决定。

## 日志
""",
    "pain": """
## 痛点（人话）
{title}

## ① 实验验证
- 对照实验与复现情况见 verified_by / replicated。

## ② 后果：在什么真实场景下、坏到什么程度
- 见 scenario / magnitude / harm_sources（领域权威资料或临床报告）。

## ③ 简单修复是否不够（必须真跑）
- 见 naive_fixes：每条写修复办法、实验编号、结果。

## ④ 领域内是否没解决好
- 见 prior_work：每条写出处与它没解决的地方。

## 数学 / 理论抽象（给方法设计用）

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
    for k, spec in KINDS.items():
        if re.fullmatch(r"%s%s\d{3,}" % (spec["prefix"], re.escape(spec["sep"])), str(record_id)):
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
        if kind in NO_NEXT_KINDS and set(NO_NEXT_FIELDS) & _protected(fields):
            raise RHError("发现和痛点不写下一步，下一步由研究员决定（docs/DESIGN_SOUL.md ⑧）")
        if kind == "pain" and "verdict" in _protected(fields) and (fields or {}).get("verdict") != "pending":
            raise RHError("新痛点的裁决只能是 pending，由研究员之后裁决")
        for k, v in (fields or {}).items():
            if v is not None:
                meta[k] = v
        if kind == "why":
            from .inquiry import validate
            validate(project, meta)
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


NO_NEXT_KINDS = ("finding", "pain")
NO_NEXT_FIELDS = ("next", "next_step", "next_steps", "suggestion", "suggestions", "todo", "recommendation", "建议", "下一步", "推荐")


def _protected(fields):
    return {re.sub(r"[\s-]+", "_", str(k).strip().casefold()) for k in fields or {}}


def update(project: Path, record_id: str, fields: Optional[Dict[str, Any]] = None,
           log: Optional[str] = None, add: Optional[Dict[str, List[Any]]] = None, *,
           expected_task: Optional[Dict[str, Any]] = None, human_verdict: bool = False) -> Path:
    """human_verdict is set only by findings.curate after the human check (CLI or dashboard)."""
    kind = kind_of(record_id)
    if kind in NO_NEXT_KINDS and set(NO_NEXT_FIELDS) & (_protected(fields) | _protected(add)):
        raise RHError("发现和痛点不写下一步，下一步由研究员决定（docs/DESIGN_SOUL.md ⑧）")
    if kind == "pain" and "verdict" in (_protected(fields) | _protected(add)) and not human_verdict:
        raise RHError("痛点裁决只能由研究员在看板或 `rh pain judge` 给出")
    with file_lock(Path(project) / ".research" / "locks" / ("%s.lock" % kind)):
        meta, body, p = load(project, record_id)
        if kind == "task" and expected_task is not None:
            from .collection import filed
            if record_id in filed(project):
                raise RHError("任务已移入回收站")
        if expected_task is not None and any(
            meta.get(k) != expected_task.get(k) for k in ("title","owner","status","dispatch","human_plan","write_scope","acceptance")
        ):
            raise RHError("任务已变化，请重新查看最新方案和反馈")
        if kind in ("why", "idea", "hyp"):
            changes = ["%s 从 %s 变为 %s" % (k, meta.get(k) or "未定", v) for k, v in (fields or {}).items()
                       if k != "history" and meta.get(k) != v]
            if changes or log:
                meta.setdefault("history", []).append({"at": now_iso(), "by": os.environ.get("RH_AGENT", "human"),
                    "text": "。".join(changes + ([log] if log else []))})
        for k, v in (fields or {}).items():
            meta[k] = v
        for k, vals in (add or {}).items():
            cur = as_list(meta.get(k))
            for v in vals:
                if v not in cur:
                    cur.append(v)
            meta[k] = cur
        if kind == "why" and (fields or add):
            from .inquiry import validate
            if {"id", "sources", "parent"} & (set(fields or {}) | set(add or {})):
                raise RHError("追问的来源和父问题不可改写。请创建新分支")
            validate(project, meta)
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


THOUGHT_KINDS = ("why", "hyp", "idea")


def thought_settings(project: Path) -> Dict[str, Dict[str, str]]:
    """Personal curation is separate from scientific status, authorship and source files."""
    path = Path(project) / ".research" / "thoughts.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise RHError("无法读取想法整理记录，请检查 .research/thoughts.json") from exc
    if not isinstance(data, dict) or not all(
            isinstance(v, dict) and re.fullmatch(r"[QHI][0-9]{3,}|N[0-9]{4,}", key)
            and v.get("proposed_by", "unknown") in ("human", "ai", "unknown")
            and ("deleted_at" not in v or (not key.startswith("N") and isinstance(v["deleted_at"], str)))
            for key, v in data.items()):
        raise RHError("想法整理记录损坏，请检查 .research/thoughts.json")
    return data


def curate(project: Path, ids: List[str], op: str, origin: Optional[str] = None) -> Dict[str, Any]:
    """Validate the entire selection before replacing the project-wide settings atomically.

    Notes use their own delete/restore journal. Only the proposer label is shared.
    """
    if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
        raise RHError("请勾选要整理的记录")
    if op not in ("delete", "restore", "origin"):
        raise RHError("未知的整理操作")
    if op == "origin" and origin not in ("human", "ai", "unknown"):
        raise RHError("请选择有效的提出者")
    selected = set(ids)
    with file_lock(Path(project) / ".research/locks/thoughts.lock"):
        data = thought_settings(project)
        valid = set()
        for kind in THOUGHT_KINDS:
            prefix = KINDS[kind]["prefix"]
            if not any(rid.startswith(prefix) for rid in selected):
                continue
            valid.update(r["id"] for r in list_records(project, kind, include_deleted=True)
                         if r.get("status") != "malformed" and re.fullmatch(prefix + r"[0-9]{3,}", r["id"]))
        if op == "origin" and any(rid.startswith("N") for rid in selected):
            from . import notes
            valid.update(n["id"] for n in notes.list_notes(project) if n["type"] in ("idea", "question"))
        if not selected.issubset(valid):
            raise RHError("所选记录不存在或不支持这项操作，请刷新后重试")
        stamp = now_iso()
        for rid in sorted(selected):
            flags = data.setdefault(rid, {})
            if bool(flags.get("deleted_at")) != (op == "restore"):
                raise RHError("%s 的状态已变化，请刷新后重新选择" % rid)
            if op == "delete":
                flags["deleted_at"] = stamp
            elif op == "restore":
                del flags["deleted_at"]
            else:
                flags["proposed_by"] = origin
            if not flags:
                del data[rid]
        write_json(Path(project) / ".research/thoughts.json", data)
    return {"ids": sorted(selected), "op": op}


EVIDENCE_FIELDS = {"obs":"source_exps", "why":"sources", "finding":"exps", "pain":"verified_by"}


def withdrawn_source(project, kind, meta):
    from .collection import inactive_evidence
    return kind in EVIDENCE_FIELDS and inactive_evidence(project, as_list(meta.get(EVIDENCE_FIELDS[kind])))


def restricted_file(project, target):
    """Raw logs and old composite results must not bypass the activity filters."""
    from .collection import retained, visibility
    relpath = target.relative_to(Path(project).resolve())
    if len(relpath.parts) < 2:
        return False
    if relpath.parts[0] == 'experiments':
        return retained(project, relpath.parts[1])
    if relpath.as_posix() in ('research/data-checks.json', 'research/requests.json', 'research/notes/journal.jsonl'):
        # Raw indexes can contain references to inactive records. Use the filtered views.
        return True
    if relpath.parts[0] != 'research' or target.suffix != '.md':
        return False
    if relpath.parts[1] == 'tasks':
        return target.stem.split('-')[0] in visibility(project)['withdrawn']
    for kind in EVIDENCE_FIELDS:
        if relpath.parts[1] == KINDS[kind]['dir']:
            return withdrawn_source(project, kind, read_doc(target)[0])
    return False


def list_records(project: Path, kind: str, status: Optional[str] = None, *,
                 include_deleted: bool = False) -> List[Dict[str, Any]]:
    d = record_dir(project, kind)
    out = []
    if not d.is_dir():
        return out
    from .collection import filed, visibility
    withdrawn = visibility(project)['withdrawn'] if kind == 'task' else {}
    settings = thought_settings(project) if kind in THOUGHT_KINDS else {}
    if kind in ("obs","task","decision"):
        settings = {k: {"deleted_at":v} for k,v in filed(project).items()}
    for p in sorted(d.glob("*.md")):
        try:
            meta, _ = read_doc(p)
        except Exception as exc:  # keep listing even if one file is malformed
            meta = {"id": p.stem.split("-")[0], "title": p.stem, "status": "malformed", "error": str(exc)}
        if not isinstance(meta.get("id"), str) or not meta.get("id"):
            continue
        if not include_deleted and withdrawn_source(project, kind, meta):
            continue
        if meta["id"] in withdrawn:
            meta.pop("delivery", None)
            meta["_withdrawn"] = True
        flags = settings.get(meta["id"], {})
        if flags.get("deleted_at"):
            if not include_deleted:
                continue
            meta["_deleted_at"] = flags["deleted_at"]
        if flags.get("proposed_by"):
            meta["proposed_by"] = flags["proposed_by"]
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
        if k == "sources":
            out.extend((k, x) for x in as_list(v) if isinstance(x, str) and re.fullmatch(r"N\d{4,}|WR-\d{3,}", x))
        if k in ("id", "_path", "history"):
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
    """Approvals and decisions require a separate human terminal."""
    active_markers = [k for k in AGENT_ENV_MARKERS if os.environ.get(k)]
    if active_markers or not sys.stdin.isatty():
        why = ("检测到 AI Agent 会话环境：%s" % ", ".join(active_markers)) if active_markers else "检测到非交互环境"
        raise RHError(
            "%s 需要人类研究员在看板或独立终端中执行（%s）。" % (action, why)
        )


def _journal(project: Path) -> Path:
    return Path(project) / ".research" / "approvals.jsonl"


def journal_approval(project: Path, task_id: str, write_scope: List[Any], note: Optional[str] = None,
                     by: Optional[str] = None, via: str = "cli", client: str = "", batch=None) -> Dict[str, Any]:
    """Append-only record of a human approval; write access is checked against it, not only frontmatter."""
    import json as _json

    entry = {"task": task_id, "write_scope": [str(x) for x in as_list(write_scope)],
             "by": by or os.environ.get("USER", "human"), "at": now_iso(), "note": note or "", "via": via}
    if client:
        entry["client"] = client[:200]
    if batch:
        entry["batch"] = batch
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


def review_version(task):
    """Bind the approval button to the exact proposal, evidence, feedback and scope shown."""
    fields = ("id", "title", "owner", "dispatch", "human_plan", "write_scope", "acceptance")
    proposal = {k:task.get(k) for k in fields}
    return hashlib.sha256(json.dumps(proposal, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def check_review(task, version):
    if task.get("dispatch") and (not version or version != review_version(task)):
        raise RHError("方案或反馈已更新，请刷新并审阅当前版本")


def approve_task(project: Path, task_id: str, note: Optional[str] = None, by: Optional[str] = None,
                 via: str = "cli", client: str = "", version: str = "", selected=None) -> Dict[str, Any]:
    """Human approval of a task (callers must have established that a human is acting)."""
    meta, _, _ = load(project, task_id)
    from .collection import filed
    if task_id in filed(project):
        raise RHError("任务已移入回收站")
    scope = as_list(meta.get("write_scope"))
    who = by or os.environ.get("USER", "human")
    fields: Dict[str, Any] = {"status": "approved", "approved_by": who, "approved_at": now_iso(),
                              "approved_via": via}
    if isinstance(meta.get("dispatch"), dict):
        disp = dict(meta["dispatch"])
        if disp.get("mode") != "plan_first":
            raise RHError("只读摸底不进入实验审批")
        if via == "dashboard":
            check_review(meta, version)
        if (meta["status"] not in ("todo","blocked") or disp.get("stage") != "plan_ready"
                or not disp.get("plan") or disp.get("plan") != meta.get("human_plan")):
            raise RHError("请先等 AI 提交最新方案，再审阅批准")
        from . import outline
        review = disp["plan"].get("review", {})
        if outline.confirm_batches(project):
            outline.check_batch(project, meta, review, selected=selected)
            titles = [r["title"] for b in review["outline"]["branches"] for r in b.get("runs", [])]
            if selected is None and via == "cli":
                selected = titles
            if (not isinstance(selected, list) or not selected or not all(t in titles for t in selected)
                    or len(selected) != len(set(selected))):
                raise RHError("请逐项勾选本轮要执行的实验。未选项不获授权。")
            disp["selected"] = [x for x in titles if x in selected]
        elif selected is not None:
            raise RHError("该课题未开启按项确认，请刷新看板")
        disp["stage"] = "approved"
        disp["approved_at"] = fields["approved_at"]
        if note:
            disp["approval_note"] = note
        fields["dispatch"] = disp
    update(project, task_id, fields=fields, expected_task=meta,
           log="人类批准（%s；write_scope=%s）" % (via, ", ".join(str(x) for x in scope)) + ("：" + note if note else ""))
    batch = review_version(dict(meta, **fields)) if fields.get("dispatch", {}).get("selected") else None
    return journal_approval(project, task_id, scope, note, who, via, client, batch)


def create_dispatch(project: Path, prompt: str, *, title: Optional[str] = None,
                    mode: str = "plan_first", assignee: str = "auto",
                    budget_hint: str = "", about: Optional[List[str]] = None,
                    by: str = "human", via: str = "dashboard", root=None) -> Dict[str, Any]:
    """Chat and board share an idempotent intake, including concurrent double-clicks."""
    with file_lock(Path(project)/".research/locks/dispatch.lock"):
        if root:
            from .outline import require_root
            if mode != "plan_first":
                raise RHError("仅实验轮次指定所属主线")
            require_root(project, root)
            about = list(dict.fromkeys([root] + (about or [])))
        for task in reversed(list_records(project, "task")):
            disp = task.get("dispatch") or {}
            if (task.get("status") in ("done", "cancelled") or (task.get("_withdrawn") and task.get("status") == "review")
                    or disp.get("mode") != mode or disp.get("root") != root
                    or (root and task.get("status") == "review")
                    or disp.get("prompt") != (prompt or "").strip()):
                continue
            if ((budget_hint and disp.get("budget_hint") != budget_hint.strip())
                    or (about and task.get("related") != about)
                    or (assignee != "auto" and task.get("owner") != assignee)):
                raise RHError("同一原话已有 %s，但约束不同。补充要求请记在原任务，独立探索请注明区别" % task["id"])
            return {"task_id":task["id"], "note_id":disp.get("note_id"), "task":task,
                    "path":str(Path(project)/task["_path"]), "reused":True}
        return _create_dispatch(project, prompt, title=title, mode=mode, assignee=assignee,
                                budget_hint=budget_hint, about=about, by=by, via=via, root=root)


def _create_dispatch(project, prompt, *, title, mode, assignee, budget_hint, about, by, via, root):
    from . import notes as _notes

    prompt = (prompt or "").strip()
    if not prompt:
        raise RHError("请写下你想让 AI 探索的问题或实验想法")
    if mode not in ("plan_first", "explore_only", "mainline"):
        raise RHError("请选择研究主线、设计一轮或只读摸底")
    if assignee not in ("auto", "codex_coder", "agy_brain", "agy_coder", "codex_critic"):
        raise RHError("未知的指派对象：%s" % assignee)
    short_title = (title or "").strip()
    if not short_title:
        first_line = re.split(r"[。！？\n；;]", prompt)[0].strip()
        short_title = first_line[:44] + ("…" if len(first_line) > 44 else "")
    owner = "codex_coder" if assignee == "auto" else assignee
    if mode == "explore_only" and assignee == "auto":
        owner = "agy_brain"
    rel_ids = [str(x).strip() for x in (about or []) if str(x).strip()]
    stamp = now_iso()
    dispatch_meta: Dict[str, Any] = {
        "is_dispatch": True,
        "via": via,
        "stage": "awaiting_plan",
        "mode": mode,
        "assignee_pref": assignee,
        "prompt": prompt,
        "budget_hint": (budget_hint or "").strip(),
        "created": stamp,
        "plan": None,
        "feedback": [],
    }
    plan_first = mode == "plan_first"
    if root:
        dispatch_meta["root"] = root
    mode_desc = "先查证并提交方案，研究员批准后执行" if plan_first else "只读摸底，汇报证据，不改代码、不跑实验"
    instructions = (
        "1. 读 research-copilot 的 references/dispatch.md。复用已有回答，只问会改变结论或范围的关键问题，记录人类回答和 AI 假设。\n"
        "2. 用 rh task tree 读总问题，rh data find 复用核查。按用途补查，实查知识库、原文、实现与反例。取证 JSON 的 outline 分清本轮覆盖、条件分支与缺口。\n"
        "3. 用 `rh task plan <本任务ID> --evidence <取证JSON> --summary … --design … --guardrail … --cost …` 提交人话方案。\n"
        "4. 只详细设计本轮互不依赖的实验。等人类逐项确认后按 `rh exp` 登记所选项，复盘时直接回答原问题。"
        if plan_first else "核对上下文和外部依据后直接答复，记录来源和局限，不转成实验。"
    )
    if mode == "mainline":
        dispatch_meta["stage"] = "awaiting_frame"
        mode_desc = "先定主线，暂不设计或运行实验"
        instructions = "用 rh task frame 记录总问题、要做的判断、边界与不同角度。等研究员提出设计一轮再开独立任务。"
    elif root:
        instructions = "先读 rh task tree %s --overview，比对未覆盖角度、未完成项和有价值的深入方向。\n" % root + instructions
    body = (
        f"## 人类派活原话\n{prompt}\n\n"
        f"## 推进方式\n- 模式：{mode_desc}\n"
        + (f"- 预算/约束提醒：{budget_hint.strip()}\n" if budget_hint and budget_hint.strip() else "")
        + (f"- 关联记录：{', '.join(rel_ids)}\n" if rel_ids else "")
        + "\n## 给 AI 的接单要求\n" + instructions + "\n\n## 日志\n"
    )
    tid, path = create(project, "task", short_title, fields={
        "status": "todo",
        "owner": owner,
        "proposed_by": "human",
        "write_scope": [],
        "acceptance": ["审阅方案并获批后完成验证，回答原问题并说明证据边界" if plan_first else mode_desc],
        "related": rel_ids,
        "dispatch": dispatch_meta,
    }, body=body)
    origin = "聊天" if via == "chat" else "看板"
    note_txt = "【%s派活 %s】%s（%s）" % (origin, tid, prompt, mode_desc)
    if budget_hint and budget_hint.strip():
        note_txt += " 预算提示 " + budget_hint.strip()
    if len(note_txt) > _notes.MAX_TEXT:
        note_txt = note_txt[:500] + "… 原话全文见 " + tid
    n = _notes.add(project, note_txt, "note" if mode == "mainline" else "todo",
                   [tid] + rel_ids, via=via, by=by)
    dispatch_meta["note_id"] = n["id"]
    update(project, tid, fields={"dispatch": dispatch_meta})
    meta, _, _ = load(project, tid)
    return {"task_id": tid, "note_id": n["id"], "path": str(path), "task": meta}


def submit_task_plan(project: Path, task_id: str, *, summary: str, design: str = "",
                     guardrails: Optional[List[str]] = None, cost: str = "",
                     write_scope: Optional[List[str]] = None,
                     acceptance: Optional[List[str]] = None,
                     by: Optional[str] = None, evidence: Optional[str] = None) -> Dict[str, Any]:
    """Attach a human-friendly execution plan to a task so the human can approve it on the dashboard."""
    summary = (summary or "").strip()
    if len(summary) < 6:
        raise RHError("--summary 必填：用一两句大白话说清准备怎么做")
    meta, _, _ = load(project, task_id)
    from .planning import check_plan
    rationale, evidence_log, review = check_plan(project, meta, evidence, design, guardrails or [], cost)
    design = design.strip() + rationale
    who = by or os.environ.get("RH_AGENT", "ai")
    stamp = now_iso()
    clean_guards = [str(g).strip() for g in (guardrails or []) if str(g).strip()]
    plan = {
        "summary": summary,
        "design": (design or "").strip(),
        "guardrails": clean_guards,
        "cost": (cost or "").strip(),
        "by": who,
        "at": stamp,
    }
    if evidence_log:
        plan["evidence_id"] = hashlib.sha256(evidence_log.encode()).hexdigest()
        plan["review"] = review
    fields: Dict[str, Any] = {"human_plan": plan}
    if write_scope is not None:
        fields["write_scope"] = [str(x).strip() for x in write_scope if str(x).strip()]
    if acceptance is not None and acceptance:
        fields["acceptance"] = [str(x).strip() for x in acceptance if str(x).strip()]
    if isinstance(meta.get("dispatch"), dict):
        disp = dict(meta["dispatch"])
        if meta.get("status") not in ("todo", "blocked") or disp.get("stage") not in (
            "awaiting_plan", "changes_requested", "plan_ready"
        ):
            raise RHError("不能直接改写已批准或已结束的派活方案。人类提出修改时先登记反馈")
        disp["plan"] = plan
        disp["stage"] = "plan_ready"
        fields["dispatch"] = disp
    log_parts = ["提交人话方案：%s" % summary]
    if design:
        log_parts.append("设计：%s" % design.strip())
    if clean_guards:
        log_parts.append("关键防误解设定：%s" % "；".join(clean_guards))
    if cost:
        log_parts.append("预计成本：%s" % cost.strip())
    update(project, task_id, fields=fields, log=" ｜ ".join(log_parts) + evidence_log,
           expected_task=meta)
    updated_meta, _, _ = load(project, task_id)
    return updated_meta


def feedback_task(project: Path, task_id: str, feedback_text: str, *,
                  by: str = "human", via: str = "dashboard") -> Dict[str, Any]:
    """Record human revision requests on a task/dispatch plan from the dashboard."""
    from . import notes as _notes

    feedback_text = (feedback_text or "").strip()
    if not feedback_text:
        raise RHError("请填写你的补充或修改意见")
    meta, _, _ = load(project, task_id)
    if meta["status"] in ("done", "cancelled"):
        raise RHError("这项任务已经结束")
    stamp = now_iso()
    disp = dict(meta.get("dispatch") or {
        "is_dispatch": True,
        "mode": "plan_first",
        "assignee_pref": meta.get("owner") or "auto",
        "prompt": meta.get("title") or "",
        "created": meta.get("created") or stamp,
        "plan": meta.get("human_plan"),
        "feedback": [],
    })
    fb_list = list(disp.get("feedback") or [])
    fb_list.append({"text": feedback_text, "by": by, "via": via, "at": stamp})
    disp["feedback"] = fb_list
    disp["stage"] = "changes_requested"
    fields: Dict[str, Any] = {"dispatch": disp}
    for k in ("approved_by", "approved_at", "approved_via"):
        if k in meta:
            fields[k] = None
    disp.pop("approved_at", None)
    disp.pop("approval_note", None)
    disp.pop("selected", None)
    if meta.get("status") in ("approved", "in_progress", "review"):
        fields["status"] = "todo"
    update(project, task_id, fields=fields, expected_task=meta,
           log="人类补充/修改意见（%s）：%s" % (via, feedback_text))
    _notes.add(project, "【方案修改意见 %s】%s" % (task_id, feedback_text),
               "note" if disp.get("mode") == "mainline" else "todo", [task_id], via=via, by=by)
    updated_meta, _, _ = load(project, task_id)
    return updated_meta


def complete_task(project: Path, task_id: str, note: Optional[str] = None, *,
                  by: str = "human", via: str = "dashboard", skip_version=None) -> Dict[str, Any]:
    """Allow human to accept & archive a finished/review task directly on the dashboard."""
    from . import notes as _notes

    meta, _, _ = load(project, task_id)
    skip = skip_version is not None
    if skip:
        check_review(meta, skip_version)
        if (via != "dashboard" or meta.get("status") not in ("todo","blocked")
                or (meta.get("dispatch") or {}).get("stage") != "plan_ready"):
            raise RHError("只能略过当前待审轮次")
    if meta.get("status") == "done":
        return meta
    fields: Dict[str, Any] = {"status": "done"}
    note_id = None
    if isinstance(meta.get("dispatch"), dict):
        disp = dict(meta["dispatch"])
        disp["stage"] = "skipped" if skip else "done"
        if skip:
            disp["selected"] = []
        disp["completed_at"] = now_iso()
        note_id = disp.get("note_id")
        fields["dispatch"] = disp
    update(project, task_id, fields=fields, expected_task=meta,
           log="研究员略过本轮，不执行任何实验" if skip else
               "人类验收归档（%s）%s" % (via, ("：" + note.strip()) if note and note.strip() else ""))
    # Close only the generated dispatch reminders. Preserve human notes and the original wording.
    if meta.get("dispatch"):
        for n in _notes.list_notes(project, ntype="todo", about=task_id, status="open"):
            if n["id"] == note_id or n["text"].startswith("【方案修改意见 %s】" % task_id):
                _notes.change(project, n["id"], "done", via=via, by=by)
    updated_meta, _, _ = load(project, task_id)
    return updated_meta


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


def _latest_approval(project, task_id):
    j = _journal(project)
    found = None
    if not j.is_file():
        return None
    for line in j.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("task") == task_id:
            found = e
    return found


def approved_scope(project: Path, task_id: str) -> Optional[List[str]]:
    """write_scope of the latest journaled human approval of task_id, or None if never approved."""
    approval = _latest_approval(project, task_id)
    return list(approval.get("write_scope") or []) if approval else None


def check_dispatch_approval(project: Path, task_id: Optional[str]) -> None:
    """Check again at launch, since feedback may arrive after registration."""
    if not task_id:
        return
    if kind_of(task_id) != "task":
        raise RHError("--task 需要任务编号")
    from .collection import filed
    if task_id in filed(project):
        raise RHError("任务已移入回收站")
    task, _, _ = load(project, task_id)
    disp = task.get("dispatch")
    if not disp:
        return
    approval = _latest_approval(project, task_id) or {}
    scope = approval.get("write_scope")
    if (approval.get("batch") or disp.get("selected")) and approval.get("batch") != review_version(task):
        raise RHError("方案或勾选项与人类批准记录不一致，请重新确认")
    if (disp.get("mode") != "plan_first" or disp.get("stage") != "approved" or not disp.get("plan")
            or task.get("status") not in ("approved", "in_progress") or not task.get("approved_by")
            or scope is None or any(str(path) not in scope for path in as_list(task.get("write_scope")))):
        raise RHError("%s 的当前派活方案和范围尚未获人类批准，不能登记或启动实验" % task_id)
