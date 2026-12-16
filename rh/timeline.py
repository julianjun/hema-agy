"""Research timeline: what we thought, why we did it, what we learned, what comes next.

Read-only. Merges direction changes, human notes, records, experiments and agent handoffs into one
time-ordered story, plus a per-experiment "story card". Used by `rh timeline` and the dashboard.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import ledger, notes, records
from .util import RHError, find_project, read_json

KIND_LABEL = {"direction": "🧭 方向", "note": "📝 笔记", "obs": "🔍 现象", "hyp": "🤔 假设", "idea": "💡 Idea",
              "decision": "⚖️ 决策", "task": "🛠 任务", "exp": "🧪 实验", "handoff": "🤝 交接", "web": "🌐 网页调研"}
NOTE_LABEL = {"idea": "💡 想法", "insight": "🎯 收获", "todo": "➡️ 下一步", "question": "❓ 疑问", "note": "📝 笔记"}


def _ev(at: Optional[str], kind: str, rid: str, title: str, **kw: Any) -> Optional[Dict[str, Any]]:
    if not at:
        return None
    e = {"at": str(at), "kind": kind, "label": KIND_LABEL.get(kind, kind), "id": rid, "title": title or ""}
    e.update({k: v for k, v in kw.items() if v not in (None, "", [])})
    return e


def events(project: Path, limit: int = 400) -> List[Dict[str, Any]]:
    project = Path(project)
    out: List[Optional[Dict[str, Any]]] = []
    for n in notes.list_notes(project):
        kind = "direction" if n["type"] == "direction" else "note"
        e = _ev(n.get("created"), kind, n["id"], n["text"].splitlines()[0][:120], text=n["text"],
                note_type=n["type"], why=n.get("why"), about=n.get("about"), by=n.get("by"),
                status=n.get("status"))
        if e and kind == "note":
            e["label"] = NOTE_LABEL.get(n["type"], e["label"])
        out.append(e)
    for kind in ("obs", "hyp", "idea", "decision", "task"):
        for r in records.list_records(project, kind):
            rid, title = r.get("id"), r.get("title")
            extra: Dict[str, Any] = {"status": r.get("status"), "by": r.get("author"), "path": r.get("_path")}
            if kind == "hyp":
                extra["why"] = ", ".join(str(x) for x in (r.get("motivated_by") or []))
                extra["next"] = r.get("next")
            if kind == "idea":
                extra["verdict"] = r.get("verdict")
            out.append(_ev(r.get("created"), kind, rid, title, **extra))
            if kind == "decision" and r.get("decided_at"):
                out.append(_ev(r.get("decided_at"), kind, rid, "拍板：%s → %s" % (r.get("question") or title,
                                                                              r.get("decided_option")),
                               by=r.get("decided_by"), status="decided"))
            if kind == "task" and r.get("approved_at"):
                out.append(_ev(r.get("approved_at"), kind, rid, "批准：%s" % title, by=r.get("approved_by"),
                               status="approved"))
    for m in ledger.list_exps(project):
        out.append(_ev(m.get("created"), "exp", m["id"], m.get("title"), why=m.get("purpose"),
                       hypothesis=m.get("hypothesis"), status="planned", exp_kind=m.get("kind")))
        concl = m.get("conclusion") if isinstance(m.get("conclusion"), dict) else None
        if concl:
            out.append(_ev(concl.get("at") or m.get("ended"), "exp", m["id"], "复盘：%s" % m.get("title"),
                           verdict=concl.get("verdict"), learned=concl.get("text"), next=concl.get("next"),
                           by=concl.get("by"), status=m.get("status")))
        elif m.get("ended"):
            out.append(_ev(m.get("ended"), "exp", m["id"], "结束（未复盘）：%s" % m.get("title"), status=m.get("status")))
    hd = project / ".research" / "handoffs"
    if hd.is_dir():
        for h in sorted(hd.iterdir())[-150:]:
            meta = read_json(h / "meta.json", {}) or {}
            out.append(_ev(meta.get("started"), "handoff", h.name, "%s · %s" % (meta.get("tier"), meta.get("purpose")),
                           status=meta.get("status"), task=meta.get("task"), by=meta.get("caller")))
    wd = project / "research" / "lit" / "web"
    if wd.is_dir():
        from .webresearch import MODES
        for w in sorted(wd.iterdir()):
            meta = read_json(w / "packet.json", {}) or {}
            if meta:
                out.append(_ev(meta.get("created"), "web", meta.get("id", w.name), meta.get("title") or w.name,
                               status=meta.get("status"),
                               why=(MODES.get(meta.get("mode")) or {}).get("label") or meta.get("mode")))
    evs = [e for e in out if e]
    evs.sort(key=lambda e: e["at"], reverse=True)
    return evs[:limit]


def exp_story(project: Path, exp_id: str) -> Dict[str, Any]:
    """One experiment as a story: why → setup → result → learned → next, plus attached notes."""
    m = ledger.load_meta(project, exp_id)
    concl = m.get("conclusion") if isinstance(m.get("conclusion"), dict) else {}
    hyp = None
    if m.get("hypothesis"):
        try:
            hm, _, _ = records.load(project, m["hypothesis"])
            hyp = {"id": hm.get("id"), "statement": hm.get("statement") or hm.get("title"),
                   "support": hm.get("criteria_support"), "refute": hm.get("criteria_refute"),
                   "status": hm.get("status")}
        except RHError:
            hyp = {"id": m["hypothesis"], "statement": "(missing)"}
    return {"id": m["id"], "title": m.get("title"), "kind": m.get("kind"), "status": m.get("status"),
            "why": m.get("purpose"), "hypothesis": hyp, "baseline": m.get("baseline"), "compare_to": m.get("compare_to"),
            "command": m.get("command"), "params": m.get("params"), "metrics": m.get("metrics"),
            "verdict": concl.get("verdict"), "learned": concl.get("text"), "next": concl.get("next"),
            "created": m.get("created"), "ended": m.get("ended"),
            "notes": notes.list_notes(project, about=m["id"])}


def render(evs: List[Dict[str, Any]]) -> str:
    L: List[str] = []
    day = None
    for e in evs:
        d = e["at"][:10]
        if d != day:
            L += ["", "## %s" % d]
            day = d
        line = "- %s %s %s %s" % (e["at"][11:16], e["label"], e["id"], e["title"])
        for k, lab in (("why", "为什么"), ("verdict", "结论"), ("learned", "学到"), ("next", "下一步")):
            if e.get(k):
                line += "\n    %s：%s" % (lab, str(e[k]).replace("\n", " ")[:200])
        L.append(line)
    return "\n".join(L).strip() or "（还没有任何记录）"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh timeline", description="研究时间线：想了什么→做了什么→学到什么→下一步")
    p.add_argument("--limit", type=int, default=60)
    p.add_argument("--kind", action="append", help="只看某类：direction/note/obs/hyp/idea/decision/task/exp/handoff/web")
    p.add_argument("--exp", help="单个实验的故事卡")
    p.add_argument("--json", action="store_true")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        project = find_project()
        if a.exp:
            data: Any = exp_story(project, a.exp)
            if a.json:
                print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
            else:
                print("# %s %s [%s]" % (data["id"], data["title"], data["status"]))
                for k, lab in (("why", "为什么做"), ("verdict", "结论"), ("learned", "学到了什么"), ("next", "下一步")):
                    print("%s：%s" % (lab, data.get(k) or "（空）"))
                for n in data["notes"]:
                    print("笔记 %s：%s" % (n["id"], n["text"]))
            return 0
        evs = events(project, limit=10000)
        if a.kind:
            evs = [e for e in evs if e["kind"] in a.kind]
        evs = evs[:a.limit]
        print(json.dumps(evs, ensure_ascii=False, indent=2, default=str) if a.json else render(evs))
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0
