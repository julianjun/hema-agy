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

KIND_LABEL = {"why": "追问", "direction": "🧭 方向", "note": "📝 笔记", "obs": "🔍 现象", "hyp": "🤔 假设", "idea": "💡 Idea",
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
    for kind in records.KINDS:
        for r in records.list_records(project, kind):
            rid, title = r.get("id"), r.get("title")
            extra: Dict[str, Any] = {"status": r.get("status"), "by": r.get("author"), "path": r.get("_path")}
            if kind == "why":
                extra.update(why=r.get("observed"), next=r.get("test"))
            for change in r.get("history", []):
                out.append(_ev(change["at"], kind, rid, title, learned=change["text"], by=change.get("by")))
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
        hv = ledger.human_view(project, m)
        out.append(_ev(m.get("created"), "exp", m["id"], hv["display"].get("title") or m.get("title"), why=hv["why_human"],
                       hypothesis=m.get("hypothesis"), status="planned", exp_kind=m.get("kind")))
        concl = m.get("conclusion") if isinstance(m.get("conclusion"), dict) else None
        for prev in m.get("review_history", []):
            out.append(_ev(prev.get("at"), "exp", m["id"], "原复盘（已更新）", learned=prev.get("text"),
                           verdict=prev.get("verdict"), next=prev.get("next")))
        if concl:
            out.append(_ev(concl.get("at") or m.get("ended"), "exp", m["id"], "复盘：%s" % (hv["display"].get("title") or m.get("title")),
                           verdict=concl.get("verdict"), learned=hv["takeaway"],
                           by=concl.get("by"), status=m.get("status")))
        elif m.get("ended"):
            out.append(_ev(m.get("ended"), "exp", m["id"], "结束（未复盘）：%s" % (hv["display"].get("title") or m.get("title")), status=m.get("status")))
    from .collection import filed
    hidden = filed(project)
    hd = project / ".research" / "handoffs"
    if hd.is_dir():
        for h in sorted(hd.iterdir())[-150:]:
            if h.name in hidden:
                continue
            meta = read_json(h / "meta.json", {}) or {}
            out.append(_ev(meta.get("started"), "handoff", h.name, "%s · %s" % (meta.get("tier"), meta.get("purpose")),
                           status=meta.get("status"), task=meta.get("task"), by=meta.get("caller")))
    wd = project / "research" / "lit" / "web"
    if wd.is_dir():
        from .webresearch import MODES
        for w in sorted(wd.iterdir()):
            meta = read_json(w / "packet.json", {}) or {}
            if meta and meta.get("id") not in hidden:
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
    if m.get("hypothesis") and records.thought_settings(project).get(m["hypothesis"], {}).get("deleted_at"):
        hyp = {"id": m["hypothesis"], "statement": "已移入回收站", "deleted": True}
    elif m.get("hypothesis"):
        try:
            hm, _, _ = records.load(project, m["hypothesis"])
            hyp = {"id": hm.get("id"), "statement": hm.get("statement") or hm.get("title"),
                   "support": hm.get("criteria_support"), "refute": hm.get("criteria_refute"),
                   "status": hm.get("status")}
        except RHError:
            hyp = {"id": m["hypothesis"], "statement": "(missing)"}
    hv = ledger.human_view(project, m)
    return {"id": m["id"], "title": hv["display"].get("title") or m.get("title"), "kind": m.get("kind"), "status": m.get("status"),
            "why": hv["why_human"], "hypothesis": hyp, "baseline": m.get("baseline"), "compare_to": m.get("compare_to"),
            "command": m.get("command"), "params": m.get("params"), "metrics": m.get("metrics"),
            "observed": concl.get("observed"), "attribution": concl.get("attribution"),
            "history": m.get("review_history", []),
            "verdict": concl.get("verdict"), "learned": hv["takeaway"], "next": concl.get("next"),
            "created": m.get("created"), "ended": m.get("ended"),
            "human": hv,
            "notes": notes.list_notes(project, about=m["id"])}


def milestones(project: Path, limit: int = 120, include_infra: bool = False) -> Dict[str, Any]:
    """High-signal research milestones for human comprehension (no operational plumbing pile-up).

    Consolidates each experiment into a single story milestone, surfaces direction turns,
    major decisions, human dispatches/insights, and key scientific records (OBS/H/I), while
    filtering out low-level handoffs, merged web drafts, and intermediate status flips.
    """
    project = Path(project)
    items: List[Dict[str, Any]] = []
    infra_count = 0
    note_map: Dict[str, List[Dict[str, Any]]] = {}
    all_notes = notes.list_notes(project)
    for n in all_notes:
        for ref in (n.get("about") or []):
            note_map.setdefault(ref, []).append(n)
        if n["type"] == "direction":
            items.append({
                "at": str(n.get("created") or ""),
                "kind": "direction",
                "badge": "🧭 方向定调",
                "id": n["id"],
                "title": n["text"].splitlines()[0][:120],
                "summary": n["text"],
                "why": n.get("why") or "",
                "by": n.get("by") or "human",
            })
        elif n.get("pinned") or (n["type"] == "insight" and n.get("by") == "human"):
            items.append({
                "at": str(n.get("created") or ""),
                "kind": "insight",
                "badge": "📌 关键置顶" if n.get("pinned") else "🎯 核心收获",
                "id": n["id"],
                "title": n["text"].splitlines()[0][:110],
                "summary": n["text"],
                "about": n.get("about") or [],
                "by": n.get("by") or "human",
            })

    for d in records.list_records(project, "decision"):
        if d.get("status") == "withdrawn":
            continue
        at = str(d.get("decided_at") or d.get("created") or "")
        items.append({
            "at": at,
            "kind": "decision",
            "badge": "⚖️ 关键拍板" if d.get("status") == "decided" else "🛑 待拍板决策",
            "id": d["id"],
            "title": d.get("title") or d.get("question") or "",
            "status": d.get("status"),
            "summary": ("已定：" + str(d.get("decided_option"))) if d.get("decided_option") else (d.get("question") or ""),
            "why": "",
            "by": d.get("decided_by") or d.get("author") or "",
        })

    for t in records.list_records(project, "task"):
        disp = t.get("dispatch")
        if isinstance(disp, dict) and disp.get("is_dispatch"):
            plan = disp.get("plan") or t.get("human_plan") or {}
            items.append({
                "at": str(t.get("updated") or t.get("created") or ""),
                "kind": "dispatch",
                "badge": "🚀 人类派活",
                "id": t["id"],
                "title": t.get("title") or "",
                "status": disp.get("stage") or t.get("status"),
                "summary": disp.get("prompt") or "",
                "learned": plan.get("summary") or "",
                "by": "human",
            })

    for m in ledger.list_exps(project):
        hv = ledger.human_view(project, m)
        if hv["category"] == "infra":
            infra_count += 1
            if not include_infra:
                continue
        concl = m.get("conclusion") if isinstance(m.get("conclusion"), dict) else {}
        at = str((concl.get("at") if concl else None) or m.get("ended") or m.get("started") or m.get("created") or "")
        exp_notes = [n["text"] for n in note_map.get(m["id"], []) if n["type"] != "direction"][:2]
        items.append({
            "at": at,
            "kind": "exp",
            "category": hv["category"],
            "badge": "🔧 工具测试" if hv["category"] == "infra" else "🧪 实验节点",
            "id": m["id"],
            "title": hv["display"].get("title") or m.get("title") or "",
            "status": m.get("status"),
            "verdict": concl.get("verdict"),
            "why": hv["why_human"],
            "how": hv["how_brief"],
            "guardrails": hv["guardrails"][:3],
            "learned": hv["takeaway"],
            "headlines": hv["headline_values"],
            "human_notes": exp_notes,
            "has_visuals": bool(hv["display"].get("rows") or hv["figures"] or hv["badcases"] or hv["tables"]),
        })

    for kind, badge in (("obs", "🔍 关键现象"), ("hyp", "🤔 核心假设"), ("idea", "💡 方法构想")):
        for r in records.list_records(project, kind):
            items.append({
                "at": str(r.get("updated") or r.get("created") or ""),
                "kind": kind,
                "badge": badge,
                "id": r["id"],
                "title": r.get("title") or "",
                "status": r.get("verdict") if kind == "idea" and r.get("verdict") else r.get("status"),
                "summary": r.get("effect") or r.get("statement") or r.get("mechanism") or "",
            })

    items = [x for x in items if x.get("at")]
    items.sort(key=lambda x: x["at"], reverse=True)
    return {
        "milestones": items[:limit],
        "total": len(items),
        "hidden_infra_exps": 0 if include_infra else infra_count,
    }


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
