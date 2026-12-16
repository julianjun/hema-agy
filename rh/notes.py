"""Human research notebook: append-only, crash-safe, readable by agents.

Storage is one JSONL event log, ``research/notes/journal.jsonl``. Each line is an event
(add / edit / done / reopen / delete / restore / pin / unpin). Nothing is ever rewritten in place: an edit
or a delete is a new event, so a crash can at worst lose the line being written, and a truncated
last line is skipped on read. Every append is flushed and fsync'ed under a lock.

``research/notes/HUMAN_NOTES.md`` is regenerated from the log after every change; agents read
that file (the AGENTS block tells them to) so that human insight steers the work.

Direction changes live in the same log (type ``direction``) and are mirrored to
``research/DIRECTION.md`` and the ``current_direction`` field of ``research/project.md``.
"""
from __future__ import annotations

from .collection import active_links, filed, visibility

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .records import thought_settings
from .util import RHError, atomic_write, file_lock, find_project, now_iso, read_doc, write_doc

TYPES: Dict[str, str] = {
    "idea": "💡 想法",
    "insight": "🎯 收获",
    "todo": "➡️ 下一步",
    "question": "❓ 疑问",
    "note": "📝 笔记",
    "direction": "🧭 方向",
}
TYPE_ALIASES = {"想法": "idea", "收获": "insight", "learned": "insight", "下一步": "todo", "next": "todo",
                "疑问": "question", "笔记": "note", "方向": "direction"}
OPS = ("add", "edit", "done", "reopen", "delete", "restore", "pin", "unpin")
MAX_TEXT = 20000


def journal_path(project: Path) -> Path:
    return Path(project) / "research" / "notes" / "journal.jsonl"


def md_path(project: Path) -> Path:
    return Path(project) / "research" / "notes" / "HUMAN_NOTES.md"


def _who() -> str:
    return os.environ.get("RH_AGENT") or "human"


def norm_type(t: Optional[str]) -> str:
    t = (t or "note").strip()
    t = TYPE_ALIASES.get(t, t)
    if t not in TYPES:
        raise RHError("unknown note type %r (use: %s)" % (t, ", ".join(TYPES)))
    return t


def read_events(project: Path) -> List[Dict[str, Any]]:
    """All well-formed events; a torn last line (crash mid-write) is skipped, never fatal."""
    p = journal_path(project)
    if not p.is_file():
        return []
    out = []
    with open(p, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if isinstance(ev, dict) and ev.get("op") in OPS and ev.get("id"):
                out.append(ev)
    return out


def _append(project: Path, ev: Dict[str, Any]) -> Dict[str, Any]:
    p = journal_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(ev, ensure_ascii=False) + "\n"
    if p.is_file() and p.stat().st_size:
        with open(p, "rb") as fh:  # a torn last line (crash) must not swallow the next event
            fh.seek(-1, os.SEEK_END)
            if fh.read(1) != b"\n":
                line = "\n" + line
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())
    return ev


def _next_id(events: Iterable[Dict[str, Any]]) -> str:
    best = 0
    for ev in events:
        s = str(ev.get("id", ""))
        if s.startswith("N") and s[1:].isdigit():
            best = max(best, int(s[1:]))
    return "N%04d" % (best + 1)


def fold(events: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Replay the event log into the current state of every note."""
    notes: Dict[str, Dict[str, Any]] = {}
    for ev in events:
        nid, op = ev["id"], ev["op"]
        if op == "add":
            notes[nid] = {"id": nid, "type": ev.get("type", "note"), "text": ev.get("text", ""),
                          "about": list(ev.get("about") or []), "why": ev.get("why", ""),
                          "by": ev.get("by", "human"), "via": ev.get("via", "cli"),
                          "created": ev.get("at"), "updated": ev.get("at"), "status": "open",
                          "pinned": False, "deleted": False, "history": []}
            continue
        n = notes.get(nid)
        if n is None:
            continue
        n["updated"] = ev.get("at")
        if op == "edit":
            n["history"].append({"at": ev.get("at"), "by": ev.get("by"), "old": n["text"]})
            if "text" in ev:
                n["text"] = ev["text"]
            if "type" in ev:
                n["type"] = ev["type"]
            if "about" in ev:
                n["about"] = list(ev.get("about") or [])
        elif op == "done":
            n["status"] = "done"
            n["done_note"] = ev.get("text", "")
        elif op == "reopen":
            n["status"] = "open"
        elif op == "delete":
            n["deleted"] = True
            n["deleted_at"] = ev.get("at")
        elif op == "restore":
            n["deleted"] = False
            n.pop("deleted_at", None)
        elif op == "pin":
            n["pinned"] = True
        elif op == "unpin":
            n["pinned"] = False
    return notes


def list_notes(project: Path, include_deleted: bool = False, ntype: Optional[str] = None,
               about: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
    hidden = filed(project)
    rows = [n for n in fold(read_events(project)).values() if (include_deleted or not n["deleted"])
            and active_links(project, n, hidden)]
    if ntype:
        rows = [n for n in rows if n["type"] == norm_type(ntype)]
    if about:
        rows = [n for n in rows if about in n["about"]]
    if status:
        rows = [n for n in rows if n["status"] == status]
    settings = thought_settings(project)
    for n in rows:
        if n["type"] in ("idea", "question"):
            default = "human" if n["via"] == "dashboard" and n["by"] == "human" else "unknown"
            n["proposed_by"] = settings.get(n["id"], {}).get("proposed_by", default)
    pinned = [n for n in rows if n["pinned"]]
    rest = sorted([n for n in rows if not n["pinned"]], key=lambda n: str(n.get("created") or ""), reverse=True)
    return pinned + rest


def _lock(project: Path):
    return file_lock(Path(project) / ".research" / "locks" / "notes.lock")


def add(project: Path, text: str, ntype: str = "note", about: Optional[List[str]] = None,
        why: str = "", via: str = "cli", by: Optional[str] = None) -> Dict[str, Any]:
    text = (text or "").strip()
    if not text:
        raise RHError("note text is empty")
    if len(text) > MAX_TEXT:
        raise RHError("note too long (> %d chars); put long material in a file and link it" % MAX_TEXT)
    ntype = norm_type(ntype)
    with _lock(project):
        evs = read_events(project)
        ev = {"op": "add", "id": _next_id(evs), "type": ntype, "text": text,
              "about": [str(a).strip() for a in (about or []) if str(a).strip()],
              "why": (why or "").strip(), "by": by or _who(), "via": via, "at": now_iso()}
        _append(project, ev)
        evs.append(ev)
        _render(project, evs)
    if ntype == "direction":
        _sync_direction(project)
    return fold([ev])[ev["id"]]


def change(project: Path, nid: str, op: str, text: Optional[str] = None, ntype: Optional[str] = None,
           about: Optional[List[str]] = None, via: str = "cli", by: Optional[str] = None, *,
           direction_confirmed: bool = False) -> Dict[str, Any]:
    if op not in OPS or op == "add":
        raise RHError("bad op %r" % op)
    with _lock(project):
        evs = read_events(project)
        state = fold(evs)
        if nid not in state:
            raise RHError("note %s not found" % nid)
        if op in ("delete", "restore") and state[nid]["deleted"] != (op == "restore"):
            raise RHError("%s 的状态已变化，请刷新后重新选择" % nid)
        if (op in ("delete","restore") and via=="dashboard" and state[nid]["type"]=="direction"
                and not direction_confirmed):
            raise RHError("调整方向历史前请先确认对课题方向的影响")
        ev: Dict[str, Any] = {"op": op, "id": nid, "by": by or _who(), "via": via, "at": now_iso()}
        if text is not None:
            if len(text) > MAX_TEXT:
                raise RHError("note too long")
            ev["text"] = text.strip()
        if ntype is not None:
            ev["type"] = norm_type(ntype)
        if about is not None:
            ev["about"] = [str(a).strip() for a in about if str(a).strip()]
        if op == "edit" and not ({"text", "type", "about"} & set(ev)):
            raise RHError("edit needs --text, --type or --about")
        _append(project, ev)
        evs.append(ev)
        _render(project, evs)
        was_direction = state[nid]["type"] == "direction"
    if was_direction or ev.get("type") == "direction":
        _sync_direction(project)
    return fold(evs)[nid]


# ─── rendering for agents ──────────────────────────────────────────────────

def _original_requests(project, rows):
    withdrawn = visibility(project)["withdrawn"]
    return {n["id"] for n in rows if n["type"] == "todo" and n.get("about")
            and n["about"][0] in withdrawn and n["text"].startswith(("【聊天派活 ", "【看板派活 "))}


def _render(project: Path, evs: List[Dict[str, Any]]) -> None:
    hidden = filed(project)
    state = [n for n in fold(evs).values() if not n["deleted"] and active_links(project, n, hidden)]
    L = ["# 人类笔记（自动生成，勿手改；源文件 research/notes/journal.jsonl）", "",
         "> 给 Agent：这里是人类的判断、直觉和待办。开始任何工作前先读；与之冲突时停下来问人类。", ""]
    pinned = [n for n in state if n["pinned"]]
    original = _original_requests(project, state)
    todos = [n for n in state if n["type"] == "todo" and n["status"] == "open" and n["id"] not in original]
    if pinned:
        L += ["## 📌 置顶", ""] + [_line(n) for n in pinned] + [""]
    if todos:
        L += ["## ➡️ 未完成的下一步", ""] + [_line(n) for n in todos] + [""]
    if original:
        L += ["## 原始问题留存（有实验已收起，不自动续跑）", ""] + [
            _line(dict(n, type="note")) for n in state if n["id"] in original and not n["pinned"]] + [""]
    for t, label in TYPES.items():
        rows = [n for n in state if n["type"] == t and n["id"] not in original and not n["pinned"]
                and not (t == "todo" and n["status"] == "open")]
        if not rows:
            continue
        rows.sort(key=lambda n: str(n.get("created") or ""), reverse=True)
        L += ["## %s" % label, ""] + [_line(n) for n in rows[:200]] + [""]
    atomic_write(md_path(project), "\n".join(L).rstrip() + "\n")


def _line(n: Dict[str, Any]) -> str:
    about = (" ⟶ " + ", ".join(n["about"])) if n["about"] else ""
    done = " ✅" if n["status"] == "done" else ""
    who = "" if n.get("by") == "human" else " [%s]" % n.get("by")
    why = ("\n  - 为什么：" + n["why"]) if n.get("why") else ""
    text = n["text"].replace("\n", "\n  ")
    return "- **%s** %s%s%s%s（%s）\n  %s%s" % (n["id"], TYPES.get(n["type"], n["type"]), about, done, who,
                                             str(n.get("created") or "")[:16], text, why)


def summary(project: Path, limit: int = 5) -> Dict[str, Any]:
    """Compact view for `rh status` and the AGENTS block."""
    rows = list_notes(project)
    original = _original_requests(project, rows)
    return {"open_todos": [n for n in rows if n["type"] == "todo" and n["status"] == "open" and n["id"] not in original][:limit],
            "pinned": [n for n in rows if n["pinned"]][:limit],
            "recent": [n for n in rows if n["type"] != "direction"][:limit],
            "total": len(rows)}


# ─── direction ─────────────────────────────────────────────────────────────

def directions(project: Path) -> List[Dict[str, Any]]:
    rows = [n for n in fold(read_events(project)).values() if n["type"] == "direction" and not n["deleted"]]
    rows.sort(key=lambda n: str(n.get("created") or ""))
    return rows


def _sync_direction(project: Path) -> None:
    rows = directions(project)
    L = ["# 方向演化史（自动生成；用 `rh direction set` 或看板记录新方向）", "",
         "> 方向会变是正常的：一开始常是导师让调研的大方向，idea 在复现、诊断、探针中慢慢长出来。",
         "> 这里留下每次转向的理由，回头看时知道“当时为什么这么想”。", ""]
    for i, n in enumerate(reversed(rows)):
        tag = "（当前）" if i == 0 else ""
        L.append("## %s %s%s" % (str(n.get("created") or "")[:10], n["text"].splitlines()[0][:80], tag))
        L.append("")
        L.append(n["text"])
        if n.get("why"):
            L += ["", "**为什么转向/收敛**：" + n["why"]]
        if n["about"]:
            L += ["", "**依据**：" + ", ".join(n["about"])]
        L += ["", "_记录者：%s · %s_" % (n.get("by"), n["id"]), ""]
    atomic_write(Path(project) / "research" / "DIRECTION.md", "\n".join(L).rstrip() + "\n")
    pm = Path(project) / "research" / "project.md"
    if pm.is_file():
        try:
            meta, body = read_doc(pm)
        except Exception:
            return
        cur = rows[-1]["text"].splitlines()[0].strip() if rows else ""
        if meta.get("current_direction") != cur:
            meta["current_direction"] = cur
            write_doc(pm, meta, body)


# ─── CLI ───────────────────────────────────────────────────────────────────

def _fmt(n: Dict[str, Any]) -> str:
    flags = ("📌" if n["pinned"] else "") + ("✅" if n["status"] == "done" else "")
    about = (" → " + ",".join(n["about"])) if n["about"] else ""
    return "%s %-8s %s%s %s" % (n["id"], TYPES.get(n["type"], n["type"]), flags, about, n["text"].splitlines()[0][:100])


def build_parser(direction_mode: bool = False) -> argparse.ArgumentParser:
    if direction_mode:
        p = argparse.ArgumentParser(prog="rh direction", description="记录研究方向的演化（方向会变，理由要留下）")
        s = p.add_subparsers(dest="action", required=True)
        st = s.add_parser("set", help="记录当前方向（追加，不覆盖历史）")
        st.add_argument("text")
        st.add_argument("--why", default="", help="为什么这样定 / 为什么转向")
        st.add_argument("--about", default="", help="依据：OBS-001,EXP-003,I002 …")
        s.add_parser("show", help="打印方向演化史")
    else:
        p = argparse.ArgumentParser(prog="rh note", description="人类笔记（持久、追加式、Agent 会读）")
        s = p.add_subparsers(dest="action", required=True)
        a = s.add_parser("add")
        a.add_argument("text")
        a.add_argument("--type", default="note", help="idea|insight|todo|question|note（或 想法/收获/下一步/疑问/笔记）")
        a.add_argument("--about", default="", help="关联记录：EXP-003,H002,I001 …")
        a.add_argument("--why", default="")
        ls = s.add_parser("list")
        ls.add_argument("--type")
        ls.add_argument("--about")
        ls.add_argument("--status", choices=["open", "done"])
        ls.add_argument("--all", action="store_true", help="含已删除")
        ls.add_argument("--json", action="store_true")
        for name in ("done", "reopen", "delete", "pin", "unpin"):
            x = s.add_parser(name)
            x.add_argument("id")
            if name == "done":
                x.add_argument("--text", help="完成说明")
        e = s.add_parser("edit")
        e.add_argument("id")
        e.add_argument("--text")
        e.add_argument("--type")
        e.add_argument("--about")
    return p


def main(argv: Optional[List[str]] = None, direction_mode: bool = False) -> int:
    args = build_parser(direction_mode).parse_args(argv)
    try:
        project = find_project()
        if direction_mode:
            if args.action == "set":
                n = add(project, args.text, "direction", [x for x in args.about.split(",") if x.strip()], args.why)
                print("已记录方向 %s；历史见 research/DIRECTION.md" % n["id"])
            else:
                _sync_direction(project)
                print((Path(project) / "research" / "DIRECTION.md").read_text(encoding="utf-8"))
            return 0
        if args.action == "add":
            n = add(project, args.text, args.type, [x for x in args.about.split(",") if x.strip()], args.why)
            print("已保存 %s（research/notes/journal.jsonl）" % n["id"])
        elif args.action == "list":
            rows = list_notes(project, include_deleted=args.all, ntype=args.type, about=args.about, status=args.status)
            if args.json:
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                for n in rows:
                    print(_fmt(n))
                if not rows:
                    print("（还没有笔记）")
        elif args.action == "edit":
            about = [x for x in args.about.split(",") if x.strip()] if args.about is not None else None
            change(project, args.id, "edit", args.text, args.type, about)
            print("%s 已修改（旧版本保留在日志中）" % args.id)
        else:
            change(project, args.id, args.action, getattr(args, "text", None))
            print("%s → %s" % (args.id, args.action))
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0
