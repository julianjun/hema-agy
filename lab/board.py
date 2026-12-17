"""One plain-language picture of the project, used by `lab status`, the dashboard and research/INDEX.md."""
from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, List

from .core import P, LabError, atomic_write, read_json, read_md, read_text, short
from . import data, lines, media, rounds

WHO = {"running": "运行中", "gemini": "执笔方", "codex": "Codex", "you": "你", "done": "—"}
WHERE = {"gemini": "在 agy 里说", "codex": "在 codex 里说"}


def brief(p: P) -> Dict[str, Any]:
    meta, body = read_md(p.brief)
    title = meta.get("topic") or ""
    if not title:
        m = re.search(r"^#\s+(.+)$", body, re.M)
        title = m.group(1).strip() if m else "（还没写课题）"
    deadline = meta.get("deadline", "")
    days = None
    try:
        days = (_dt.date.fromisoformat(deadline[:10]) - _dt.date.today()).days
    except ValueError:
        pass
    return {"title": title, "venue": meta.get("venue", ""), "deadline": deadline, "days_left": days,
            "deadline_note": meta.get("deadline_note", ""), "filled": "（待填）" not in body}


def overview(p: P) -> Dict[str, Any]:
    rows = []
    waiting: List[Dict[str, Any]] = []
    for rid in rounds.list_rounds(p):
        try:
            s = rounds.round_summary(p, rid)
        except LabError:
            continue
        rows.append(s)
        for st in s["actions"]:
            if st["who"] == "you":
                waiting.append({"round": rid, "kind": st["code"], "label": st["label"], "title": s["title"]})
        d = p.round_dir(rid)
        if (d / "plan.md").is_file():
            plan = rounds.parse_plan(read_text(d / "plan.md"))
            if plan["disputes"].strip() and any(a["code"] == "approve" for a in s["actions"]):
                waiting.append({"round": rid, "kind": "dispute", "label": "两边还没谈拢的地方，等你拍板",
                                "title": s["title"]})
            lint = rounds.lint_plan(p, rid, plan)
            for w in lint["warnings"]:
                if "之前判断过不适合" in w:
                    waiting.append({"round": rid, "kind": "verdict", "label": w, "title": s["title"]})
    recent_obs = []
    for rid in reversed(rounds.list_rounds(p)[-3:]):
        d = p.round_dir(rid)
        if not (d / "observations.md").is_file():
            continue
        states = rounds.observation_states(d)
        checks = rounds.parse_check(read_text(d / "check.md"))
        replies = rounds.parse_reply(read_text(d / "reply.md"))["items"] if (d / "reply.md").is_file() else {}
        picked = {r["obs"]: r for r in lines.all_lines(p) if r.get("round") == rid}
        originals = {o["id"]: o for o in rounds.parse_observations(read_text(d / "observations.md"))["items"]}
        for oid in dict.fromkeys([*originals, *replies]):
            o = originals.get(oid) or dict(replies[oid], id=oid)
            if "回收站" in o["title"]:
                continue
            if picked.get(o["id"], {}).get("level") == "drop":
                continue
            if states.get(o["id"], {}).get("code") == "check":
                checks.pop(o["id"], None)
            rep = replies.get(o["id"], {})
            recent_obs.append({"round": rid, "id": o["id"], "title": rep.get("title") or o["title"],
                               "sure": rep.get("sure") or o["sure"],
                               "check": ("补漏升格" if oid not in originals else
                                         checks.get(oid, {}).get("mark", "?" if checks else "未核对")),
                               "reply": rep.get("kind", ""), "picked": picked.get(o["id"], {}).get("level", "")})
    gem = [c for c in _recent_calls(p) if c.get("cli") == "gemini" and c.get("by") != "doctor"]
    last_ok = max([i for i, c in enumerate(gem) if c.get("status") == "ok"] + [-1])
    failed = [c for c in gem[last_ok + 1:] if c.get("status") in ("failed", "timeout", "unavailable", "partial", "incomplete")][-3:]
    turn = [dict(a, round=r["id"], title=r["title"], who_name=WHO[a["who"]], where=WHERE.get(a["who"], ""))
            for r in reversed(rows) for a in r["actions"] if a["who"] != "done"]
    usage = [{k: c.get(k) for k in ("at", "cli", "model", "job", "round", "sec", "status")}
             for c in reversed(_recent_calls(p)[-8:])]
    return {"brief": brief(p), "rounds": rows[::-1], "turn": turn, "usage": usage, "waiting": waiting[::-1],
            "recent": recent_obs[:8], "lines": lines.visible(p)[::-1], "gemini_problems": failed,
            "datasets": [{k: v for k, v in n.items() if k != "body"} for n in data.notes(p)],
            "trash": _trash(p)}


def _recent_calls(p: P) -> List[Dict[str, Any]]:
    from .ask import calls
    rows = calls(p)
    return rows[-50:]


def _trash(p: P) -> List[Dict[str, Any]]:
    out = []
    if p.trash.is_dir():
        for d in sorted(p.trash.iterdir()):
            if d.is_dir():
                info = read_json(d / "trashed.json", {}) or {}
                out.append({"kind": "round", "id": d.name, "why": info.get("why", ""), "at": info.get("at", "")})
    for rid in rounds.list_rounds(p):
        for eid, info in rounds.trashed_exps(p, rid).items():
            out.append({"kind": "exp", "id": "%s %s" % (rid, eid), "why": info.get("why", ""), "at": info.get("at", "")})
    return out


def round_detail(p: P, rid: str, scan: bool = True) -> Dict[str, Any]:
    rid = rounds.norm_round(rid)
    d = p.round_dir(rid, include_trash=True)
    txt = lambda n: read_text(d / n)  # noqa: E731
    out: Dict[str, Any] = {"id": rid, "trashed": d.parent == p.trash}
    out["charts"] = media.charts(p, d)
    out["artifacts"] = media.diagnostics(p, rid) if scan else {}
    out["ask"] = read_md(d / "ask.md")[1]
    out["directions"] = txt("directions.md")
    out["choice"] = read_json(d / "choice.json")
    out["search"] = txt("search.md")
    if (d / "plan.md").is_file():
        plan = rounds.parse_plan(txt("plan.md"))
        out["displayed"] = {c["id"]: rounds.card_hash(c) for c in plan["cards"]}
        out["plan"] = {k: v for k, v in plan.items() if k != "body"}
        out["plan_raw"] = plan["body"]
        out["lint"] = rounds.lint_plan(p, rid, plan) if not out["trashed"] else {}
    if (d / "review.md").is_file():
        out["review"] = rounds.parse_review(txt("review.md"))
    ap = rounds.load_approval(p, rid)
    out["approval"] = {"items": rounds.decisions(p, rid), "history": ap.get("history", [])}
    out["explain"] = txt("explain.md")
    out["results"] = rounds.parse_results(txt("results.md")) if (d / "results.md").is_file() else {}
    out["results_raw"] = read_md(d / "results.md")[1] if (d / "results.md").is_file() else ""
    if (d / "observations.md").is_file():
        obs = rounds.parse_observations(txt("observations.md"))
        out["observations"] = obs["items"]
        out["nothing"] = obs["nothing"]
        out["obs_note"] = obs["note"]
        out["obs_meta"] = obs["meta"]
    out["check"] = rounds.parse_check(txt("check.md"))
    out["check_missed"] = rounds.parse_check_missed(txt("check.md"))
    out["reply"] = rounds.parse_reply(txt("reply.md")) if (d / "reply.md").is_file() else None
    out["answers"] = rounds.load_answers(p, rid)
    out["recall"] = rounds.recall_report(p, rid, out["search"]) if out["search"] else None
    notes = []
    if (d / "observations.md").is_file() and (d / "check.md").is_file():
        o_ = rounds.parse_observations(txt("observations.md"))
        notes += ["核对：" + m for m in rounds.lint_check(o_, out["check"])]
        if out["reply"]:
            notes += ["回应：" + m for m in rounds.lint_reply(o_, out["check"], out["reply"])]
    out["obs_notes"] = notes
    out["picked"] = {r["obs"]: r for r in lines.all_lines(p) if r.get("round") == rid}
    out["trash"] = rounds.trashed_exps(p, rid)
    from .runs import list_runs
    out["runs"] = list_runs(p, rid)
    if not out["trashed"]:
        out["actions"] = rounds.stages(p, rid, records=out["runs"])
        out["stage"] = out["actions"][0]
        out["states"] = rounds.observation_states(d)
        out["reminders"] = rounds.reminders(p, rid, records=out["runs"])
    return out


def status_text(p: P) -> str:
    o = overview(p)
    b = o["brief"]
    head = "课题：%s" % b["title"]
    if b["venue"]:
        head += " · 目标 %s" % b["venue"]
    if b["days_left"] is not None:
        head += " · 距截稿约 %d 天%s" % (b["days_left"], "（%s）" % b["deadline_note"] if b["deadline_note"] else "")
    out = [head, ""]
    if not o["rounds"]:
        out += ["还没有任何一轮。", "开始：在 agy 里把你想弄清的事用一句话告诉 Gemini（它会运行 lab new 记下你的原话），",
                "或者自己运行：lab new \"我想看看……\""]
    if o["turn"]:
        out.append("当前进度和可并行处理的事")
        for t in o["turn"]:
            line = "  %s · %s：%s" % (t["round"], t["who_name"], t["label"])
            if t["say"]:
                line += "\n      %s：「%s」" % (t["where"], t["say"])
            if t.get("deep"):
                line += "\n      （出方案用 Neon high：./bin/lab open gemini --deep）"
            out.append(line)
    if o["waiting"]:
        out += ["", "等你决定（打开看板最方便：lab dash）："]
        out += ["  · %s %s" % (w["round"], w["label"]) for w in o["waiting"]]
    if o["gemini_problems"]:
        out += ["", "Gemini 最近的调用问题："]
        out += ["  · %s %s：%s" % (c.get("at"), c.get("job"), short(c.get("error") or c.get("status"), 100))
                for c in o["gemini_problems"]]
    if o["recent"]:
        out += ["", "最近的发现："]
        out += ["  · %s %s %s（核对：%s）%s" % (r["round"], r["id"], r["title"], r["check"],
                                          " ⭐" if r["picked"] == "star" else "") for r in o["recent"][:5]]
    return "\n".join(out)


def write_index(p: P) -> None:
    """research/INDEX.md: what a fresh reader (Gemini web, you on GitHub) needs to find their way."""
    lines.render(p)  # refresh LINES.md and the lead dossiers too
    o = overview(p)
    b = o["brief"]
    L = ["# 课题索引（自动生成，勿手改）", "",
         "课题：**%s**%s" % (b["title"], (" · 目标 %s" % b["venue"]) if b["venue"] else ""), "",
         "先读 [BRIEF.md](BRIEF.md)（课题、目标、约束）。每一轮在 `rounds/R00x/`：ask.md 是研究员原话，"
         "plan.md 是 Gemini 的方案，review.md 是 Codex 的审稿，approval.json 是研究员的批准，"
         "results.md 只有事实，observations.md 是 Gemini 找到的意外，check.md 是 Codex 的核对，"
         "reply.md 是 Gemini 对核对的回应。", "",
         "## 现在轮到谁", ""]
    L += ["- %s · %s：%s" % (t["round"], t["who_name"], t["label"]) for t in o["turn"]] or ["- 没有进行中的轮次"]
    L += ["", "## 所有轮次", "", "| 轮次 | 主题 | 状态 |", "|---|---|---|"]
    L += ["| [%s](rounds/%s/) | %s | %s |" % (r["id"], r["id"], short(r["title"], 50).replace("|", "/"),
                                            " · ".join(a["label"] for a in r["actions"])) for r in o["rounds"]]
    changes = []
    from .runs import list_runs
    for row in o["rounds"]:
        rid = row["id"]
        for run in list_runs(p, rid):
            if run.get("decision") and run.get("note") and run["exp"] not in rounds.trashed_exps(p, rid):
                changes.append("- %s %s · %s · %s，见 [原问题和回答](rounds/%s/answers.json)" %
                               (rid, run["exp"], run["started"], run["note"], rid))
    if changes:
        L += ["", "## 按研究员回答执行的调整", ""] + changes
    L += ["", "## 线索库", "", "研究员挑过的发现在 [LINES.md](LINES.md)（只作参考，设计新实验时先独立构思）；"
          "每条的来龙去脉（当时的实验、结果、核对）在 [leads/](leads/)。", "",
          "## 数据集", ""]
    L += ["- [%s](datasets/%s.md)：%s" % (n["name"], n["slug"], n["one"] or "") for n in o["datasets"]] or ["- 还没有数据集笔记"]
    L.append("")
    atomic_write(p.index, "\n".join(L))
