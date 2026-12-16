"""Hard constraints: the few rules every later step must obey (DESIGN_SOUL ①–漏斗第一站).

Stored in research/constraints.json (source of truth) and rendered to research/CONSTRAINTS.md.
AI may record a constraint the human stated (marked by=ai); only a human may retire one.
Public constraints may be copied into web packets; private ones never leave the project.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import records
from .util import RHError, atomic_write, file_lock, find_project, now_iso, write_json

KINDS = {
    "topic": "选题范围（导师、项目或基金要求）",
    "compute": "算力与时间预算",
    "data": "数据可用性与合规",
    "venue": "目标投稿出处",
    "method": "方法上的硬性要求或禁区",
    "time": "截止日期",
    "ethics": "伦理、隐私与上传限制",
    "other": "其他",
}
MAX_TEXT = 300


def path(project: Path) -> Path:
    return Path(project) / "research" / "constraints.json"


def load(project: Path) -> List[Dict[str, Any]]:
    try:
        data = json.loads(path(project).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        raise RHError("无法读取硬约束，请核对 constraints.json，原文件未改动") from exc
    if not isinstance(data, list):
        raise RHError("research/constraints.json 损坏：应为列表")
    seen = set()
    for i, row in enumerate(data, 1):
        if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
                or not re.fullmatch(r"C[1-9]\d{0,12}", row["id"]) or row["id"] in seen
                or row.get("status") not in ("active", "retired") or row.get("kind") not in KINDS
                or not isinstance(row.get("text"), str) or type(row.get("public")) is not bool):
            raise RHError("硬约束第 %d 条格式错误或编号重复，请先检查原记录" % i)
        seen.add(row["id"])
    return data


def active(project: Path, public_only: bool = False) -> List[Dict[str, Any]]:
    return [c for c in load(project) if c.get("status") == "active" and (c.get("public") or not public_only)]


def _who() -> str:
    return "ai" if any(os.environ.get(k) for k in records.AGENT_ENV_MARKERS) else "human"


def add(project: Path, text: str, kind: str = "other", *, public: bool = True, source: str = "",
        by: Optional[str] = None, via: str = "cli") -> Dict[str, Any]:
    if not all(isinstance(v, str) for v in (text, kind, source)) or type(public) is not bool or len(source) > 300:
        raise RHError("请核对约束文字、类型、来源和公开范围")
    text = re.sub(r"\s+", " ", text).strip()
    if not 4 <= len(text) <= MAX_TEXT:
        raise RHError("约束请用一句话写清（4–%d 字）" % MAX_TEXT)
    if kind not in KINDS:
        raise RHError("约束类型可选：" + ", ".join(KINDS))
    with file_lock(Path(project) / ".research" / "locks" / "constraints.lock"):
        rows = load(project)
        for c in rows:
            if c.get("text") == text and (via == "import" or c.get("status") == "active"):
                if via != "import" and c["public"] != public:
                    raise RHError("已有同一约束但公开范围不同，未改动原记录")
                return c
        n = max([int(str(c.get("id", "C0"))[1:] or 0) for c in rows] + [0]) + 1
        row = {"id": "C%d" % n, "text": text, "kind": kind, "public": bool(public), "source": source.strip(),
               "status": "active", "by": by or _who(), "via": via, "created": now_iso()}
        rows.append(row)
        write_json(path(project), rows)
        render(project, rows)
    return row


def retire(project: Path, cid: str, reason: str, *, via: str = "cli") -> Dict[str, Any]:
    """Only a human lifts a constraint. Dashboard callers have already proven a human is acting."""
    if via != "dashboard":
        records.require_human("撤销硬约束")
    if not isinstance(cid, str) or not re.fullmatch(r"C[1-9]\d*", cid):
        raise RHError("约束编号无效")
    if not isinstance(reason, str) or len(reason) > 1000:
        raise RHError("撤销理由请用不超过 1000 字的文字")
    reason = reason.strip()
    if not reason:
        raise RHError("请写明撤销理由")
    with file_lock(Path(project) / ".research" / "locks" / "constraints.lock"):
        rows = load(project)
        for c in rows:
            if c.get("id") == cid:
                if c.get("status") != "active":
                    raise RHError("%s 已撤销" % cid)
                c.update(status="retired", retired_at=now_iso(), retired_reason=reason, retired_via=via)
                write_json(path(project), rows)
                render(project, rows)
                return c
    raise RHError("找不到约束 %s" % cid)


def render(project: Path, rows: Optional[List[Dict[str, Any]]] = None) -> str:
    rows = load(project) if rows is None else rows
    act = [c for c in rows if c.get("status") == "active"]
    lines = ["# 硬约束（每一步都必须遵守）", "",
             "> 由 `rh constraint` 维护，请勿手改。AI 每份方案、每个检索包、每个方法设计都要逐条自查。"
             "只有研究员能撤销约束。", ""]
    if not act:
        lines.append("（尚未设定。开题时请研究员用一句话写下导师要求、算力上限、数据限制等。）")
    for c in act:
        tag = "" if c.get("public", True) else " 🔒仅本地"
        src = "（来源：%s）" % c["source"] if c.get("source") else ""
        lines.append("- **%s** [%s] %s%s%s" % (c["id"], KINDS.get(c.get("kind"), c.get("kind")), c["text"], src, tag))
    retired = [c for c in rows if c.get("status") == "retired"]
    if retired:
        lines += ["", "## 已撤销（仅供追溯）"]
        lines += ["- ~~%s %s~~ — %s" % (c["id"], c["text"], c.get("retired_reason", "")) for c in retired]
    text = "\n".join(lines) + "\n"
    atomic_write(Path(project) / "research" / "CONSTRAINTS.md", text)
    return text


def brief(project: Path, public_only: bool = False) -> List[str]:
    """One line per active constraint, for prompts and handoffs."""
    return ["%s %s" % (c["id"], c["text"]) for c in active(project, public_only)]


def import_project_fields(project: Path) -> List[Dict[str, Any]]:
    """Seed constraints from legacy project.md fields once (advisor_requirements, compute, ...)."""
    from .util import read_doc
    pm = Path(project) / "research" / "project.md"
    if not pm.is_file():
        return []
    meta, _ = read_doc(pm)
    mapping = (("advisor_requirements", "topic", "导师要求"), ("compute", "compute", "project.md"),
               ("deadline", "time", "project.md"), ("data_access", "data", "project.md"),
               ("constraints", "other", "project.md"))
    out = []
    for field, kind, source in mapping:
        vals = meta.get(field)
        for v in (vals if isinstance(vals, list) else [vals]):
            v = str(v or "").strip()
            if len(v) >= 4 and not v.startswith(("（", "(")):
                row = add(project, v, kind, public=False, source=source, via="import")
                if row["status"] == "active":
                    out.append(row)
    return out


# ─── CLI ───────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh constraint", description="硬约束：每一步都必须遵守的少数规则")
    s = p.add_subparsers(dest="action", required=True)
    a = s.add_parser("add", help="记录一条约束（AI 代记研究员原话时会标注 AI 代记）")
    a.add_argument("text")
    a.add_argument("--kind", default="other", choices=list(KINDS))
    a.add_argument("--private", action="store_true", help="仅本地使用，不写入任何外发检索包")
    a.add_argument("--source", default="", help="来源，如“导师 2026-03 组会”")
    ls = s.add_parser("list")
    ls.add_argument("--all", action="store_true", help="含已撤销")
    ls.add_argument("--json", action="store_true")
    r = s.add_parser("retire", help="撤销约束（仅限研究员本人在终端执行）")
    r.add_argument("id")
    r.add_argument("--reason", required=True)
    s.add_parser("brief", help="打印给提示词用的约束清单")
    s.add_parser("import", help="从 research/project.md 的旧字段导入约束（只需一次）")
    s.add_parser("render", help="重新生成 research/CONSTRAINTS.md")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        project = find_project()
        if args.action == "add":
            row = add(project, args.text, args.kind, public=not args.private, source=args.source)
            print("%s 已记录%s：%s" % (row["id"], "（AI 代记，研究员可在看板删除）" if row["by"] == "ai" else "", row["text"]))
        elif args.action == "list":
            rows = load(project) if args.all else active(project)
            if args.json:
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                for c in rows:
                    print("%-4s %-8s %s%s" % (c["id"], c.get("kind"), c["text"], "" if c.get("status") == "active" else "（已撤销）"))
                if not rows:
                    print("尚未设定硬约束")
        elif args.action == "retire":
            c = retire(project, args.id, args.reason)
            print("%s 已撤销" % c["id"])
        elif args.action == "brief":
            print("\n".join(brief(project)) or "（无）")
        elif args.action == "import":
            rows = import_project_fields(project)
            print("导入 %d 条：%s" % (len(rows), ", ".join(c["id"] for c in rows)) if rows else "project.md 中没有可导入的约束字段")
        elif args.action == "render":
            render(project)
            print("research/CONSTRAINTS.md 已更新")
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0
