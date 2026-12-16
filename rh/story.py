"""The research story of one line: per round, what the researcher said, why the round looked
the way it did, what the web advisor proposed and how it was handled, what ran, what came out,
and what the researcher noted or saw. Derived on demand from the records, never hand-written,
so it cannot drift from the evidence.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import findings, gradients, ledger, looks, notes, outline, readable, records
from .util import RHError

VERDICTS = {"supports": "支持", "refutes": "反驳", "inconclusive": "未定", "n/a": "未判定"}


def _exp_rows(project, exps):
    rows = {}
    for e in exps:
        if ledger.infer_category(e) == "infra":
            continue
        hv = ledger.human_view(project, e)
        concl = e.get("conclusion") if isinstance(e.get("conclusion"), dict) else {}
        rows[e["id"]] = {"id": e["id"], "title": e.get("title"), "status": e.get("status"),
                         "verdict": concl.get("verdict"), "takeaway": hv.get("takeaway") or "",
                         "how": hv.get("how_brief") or "", "expect": (e.get("expectation") or {}).get("text") or "",
                         "task": e.get("task"), "figures": len(hv.get("figures") or [])}
    return rows


def line(project, root: str) -> Dict[str, Any]:
    tasks = records.list_records(project, "task")
    exps = ledger.list_exps(project)
    found = outline.trees(project, tasks, exps, tid=root)
    if not found:
        raise RHError("找不到研究主线 %s" % root)
    tree = found[0]
    by_id = {t["id"]: t for t in tasks}
    exp_rows = _exp_rows(project, [e for e in exps if e.get("task") in {r["id"] for r in tree["rounds"]}])
    all_notes = own_notes(project, tasks)
    board = findings.board(project)
    finding_rows = board["findings"] + board["folded"]
    look_rows = looks.list_looks(project)
    from . import consult
    consults = consult.list_consults(project)
    hints = gradients.entries(project, exps=exps, tasks=tasks, packets=consults)
    frame = tree.get("frame") or {}
    result = {"root": tree["root"], "goal": tree["goal"], "decision": frame.get("decision") or "",
              "boundary": frame.get("boundary") or "", "prompt": frame.get("prompt") or "",
              "feedback": [f["text"] for f in frame.get("feedback") or []],
              "angles": outline.overview(tree)["angles"] if frame or tree["rounds"] else [],
              "notes": [_note(n) for n in all_notes if tree["root"] in (n.get("about") or [])],
              "consults": [consult.brief(c) for c in consults if c.get("task") == tree["root"]],
              "gradients": [x for x in hints if x["line"] == tree["root"]], "rounds": []}
    for number, row in enumerate(tree["rounds"], 1):
        task = by_id.get(row["id"], {})
        plan = task.get("human_plan") or {}
        review = plan.get("review") or {}
        selection = review.get("selection") or {}
        mine = {eid: x for eid, x in exp_rows.items() if x["task"] == row["id"]}
        ids = set(mine) | {row["id"]}
        runs = []
        for b in row["branches"]:
            for run in b.get("runs", []):
                matched = [x for x in mine.values() if x["title"] == run["title"]]
                runs.append({"title": run["title"], "branch": b["question"], "plain": run.get("plain") or run["test"],
                             "why": run.get("why") or "", "steps": run.get("steps") or [],
                             "look_for": run.get("look_for") or "", "lane": run.get("lane") or "",
                             "from_advisor": run.get("from_advisor") or "", "changes": run.get("changes") or "",
                             "chosen": None if row["selected"] is None else run["title"] in row["selected"],
                             "exps": matched})
        named = {x["id"] for r in runs for x in r["exps"]}
        result["rounds"].append({
            "number": number, "id": row["id"], "date": (task.get("created") or "")[:10],
            "prompt": row["prompt"] or "", "feedback": [f["text"] for f in row["feedback"]],
            "status": row["status"], "stage": row["stage"], "summary": row["summary"] or "",
            "focus": selection.get("focus") or "", "reason": selection.get("reason") or "",
            "lanes": selection.get("lanes") or {}, "glossary": review.get("glossary") or {},
            "consults": [consult.brief(c) for c in consults if c.get("task") == row["id"]],
            "runs": runs, "other_exps": [x for eid, x in mine.items() if eid not in named],
            "findings": [{"id": f["id"], "title": f["title"], "starred": f["starred"],
                          "notes": [n["text"] for n in f.get("notes") or []]}
                         for f in finding_rows if set(f.get("exps") or []) & set(mine)],
            "notes": [_note(n) for n in all_notes if set(n.get("about") or []) & ids],
            "looks": [_look(x) for x in look_rows if x["exp"] in mine],
            "delivery": row["delivery"] or "",
        })
    return result


def own_notes(project, tasks=None):
    """Notes the researcher wrote, without the automatic echoes of dispatches and plan feedback."""
    tasks = records.list_records(project, "task") if tasks is None else tasks
    echoes = {(t.get("dispatch") or {}).get("note_id") for t in tasks}
    return [n for n in notes.list_notes(project)
            if n["id"] not in echoes and not n["text"].startswith(("【方案修改意见 ", "【聊天派活 ", "【看板派活 "))]


def _note(n):
    return {"id": n["id"], "text": n["text"], "at": (n.get("created") or "")[:10], "type": n.get("type"),
            "by": n.get("by") or ""}


def _look(x):
    a = x.get("answer") or {}
    return {"id": x["id"], "exp": x["exp"], "ask": x["ask"], "unusual": x["unusual"],
            "answer": looks.CHOICES.get(a.get("choice"), ""), "text": a.get("text") or ""}


def _exp_line(x):
    if x["status"] != "succeeded":
        state = {"planned": "已登记", "running": "进行中"}.get(x["status"], "未成功运行")
        return "%s %s" % (x["id"], state)
    verdict = VERDICTS.get(x["verdict"], "待复盘")
    # A number means little without the setting it ran under; the next author must see both.
    how = " ".join((x.get("how") or "").split())
    how = "（做法：%s）" % (how if len(how) <= 160 else how[:160] + "…") if how else ""
    return "%s（%s）%s%s" % (x["id"], verdict, x["takeaway"] or "尚无人话结论", how)


def render(story: Dict[str, Any], compact: bool = False) -> str:
    """compact=True drops step lists and glossaries, for handing to another model."""
    L = ["# 研究主线 %s　%s" % (story["root"], story["goal"])]
    if story["prompt"]:
        L.append("研究员最初的原话：「%s」" % story["prompt"])
    for text in story["feedback"]:
        L.append("研究员后来补充：「%s」" % text)
    if story["decision"]:
        L.append("这条主线要帮助判断：%s" % story["decision"])
    if story["boundary"]:
        L.append("范围：%s" % story["boundary"])
    if story["angles"]:
        L.append("关心的角度：" + "；".join("%s（已复盘 %d 项）" % (a["question"], a["reviewed"]) for a in story["angles"]))
    if story.get("gradients"):
        L.append("候选线索与标记（按来源区分，尚非验证结论）")
        L.extend("  " + gradients.render(x) for x in story["gradients"])
    for n in story["notes"]:
        L.append("研究员笔记 %s：「%s」" % (n["at"], n["text"]))
    if not story["rounds"]:
        L.append("\n还没有开始任何一轮。")
    for r in story["rounds"]:
        L += ["", "## 第 %d 轮（%s，%s）" % (r["number"], r["id"], r["date"] or "日期未知")]
        L.append("研究员当时说：「%s」" % r["prompt"])
        for text in r["feedback"]:
            L.append("研究员对方案的意见：「%s」" % text)
        if r["reason"]:
            L.append("为什么这样设计：" + r["reason"])
        for key, label in readable.LANES.items():
            if r["lanes"].get(key):
                L.append("  · %s：%s" % (label, r["lanes"][key]))
        for c in r["consults"]:
            L.append("%s %s（执笔：%s）：%s" % ("收获与小结" if c.get("mode") == "results" else "方案接力",
                                          c["id"], c["advisor"], c["state"]))
            if c.get("summary"):
                L.append("  %s：%s" % ("小结（执笔方解读，非实测）" if c.get("mode") == "results" else "审稿结论", c["summary"]))
            if c.get("story"):
                L.append("  对论文的意义（执笔方推测）：" + c["story"])
        if not r["runs"] and not r["other_exps"]:
            L.append("（本轮还没有具体实验）")
        for run in r["runs"]:
            tag = "" if run["chosen"] is None else ("" if run["chosen"] else "【研究员未选，没做】")
            lane = readable.LANES.get(run["lane"], "")
            L.append("- %s%s%s：%s" % (tag, run["title"], "（%s）" % lane if lane else "", run["plain"]))
            if run["why"]:
                L.append("  为什么：" + run["why"])
            if not compact and run["steps"]:
                L.append("  怎么做：" + " → ".join(run["steps"]))
            if run["from_advisor"]:
                L.append("  来自顾问 %s，本地助手的改动：%s" % (run["from_advisor"], run["changes"]))
            for x in run["exps"]:
                L.append("  结果：" + _exp_line(x))
        for x in r["other_exps"]:
            L.append("- 其他实验 %s：%s" % (x["title"], _exp_line(x)))
        for f in r["findings"]:
            L.append("发现%s：%s" % ("（研究员标红）" if f["starred"] else "", f["title"]))
            for text in f["notes"]:
                L.append("  研究员批注：「%s」" % text)
        for look in r["looks"]:
            L.append("看图 %s：%s → 研究员：%s%s" % (look["id"], look["ask"], look["answer"] or "还没看",
                                                 ("，" + look["text"]) if look["text"] else ""))
        for n in r["notes"]:
            L.append("研究员笔记 %s：「%s」" % (n["at"], n["text"]))
        if r["delivery"]:
            L.append("本轮交付：" + r["delivery"])
        if not compact and r["glossary"]:
            L.append("术语：" + "；".join("%s＝%s" % kv for kv in r["glossary"].items()))
    return "\n".join(L)
