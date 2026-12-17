"""Leads ("gradients"): observations the researcher decided to remember.

Only the researcher curates (dashboard or `lab keep` in their own terminal):
  star  ⭐ 值得关注   — kept, shown first, the researcher may say why
  keep  📎 留档       — kept for reference, low priority
  drop  🗑 不要       — recorded so the round counts as curated, never shown to assistants

Nothing here is injected into any prompt.  LINES.md tells assistants to design
independently first and to treat leads as references, never as premises.

Every kept lead also gets research/leads/L3.md: where it came from (the researcher's words, the
experiment cards as approved, the facts Codex recorded, the runs with command, commit and data,
Gemini's observation, Codex's check and Gemini's reply).  These dossiers are rebuilt from the round
files whenever LINES.md is rendered, so a later assistant asked to dig into a lead knows exactly
what was done, not only the conclusion.  Dropped or binned leads lose their dossier.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .core import P, LabError, atomic_write, norm_item, norm_round, now, read_jsonl, read_md, read_text, write_jsonl
from . import rounds

LEVELS = {"star": "⭐ 值得关注", "keep": "📎 留档", "drop": "🗑 不要"}


def all_lines(p: P) -> List[Dict[str, Any]]:
    return read_jsonl(p.lines)


def curated_ids(p: P, rid: str) -> set:
    return {r["obs"] for r in all_lines(p) if r.get("round") == rid}


def keep(p: P, rid: str, oid: str, level: str, why: str = "", via: str = "terminal") -> Dict[str, Any]:
    rid, oid = norm_round(rid), norm_item(oid, "O")
    if level not in LEVELS:
        raise LabError("选 star / keep / drop 之一。")
    d = p.round_dir(rid)
    obs = {o["id"]: o for o in rounds.parse_observations(read_text(d / "observations.md"))["items"]}
    rep_items = rounds.parse_reply(read_text(d / "reply.md"))["items"] if (d / "reply.md").is_file() else {}
    if oid not in obs and oid not in rep_items:
        raise LabError("%s 里没有 %s。" % (rid, oid))
    o = obs.get(oid)
    rep = rep_items.get(oid)
    check = rounds.parse_check(read_text(d / "check.md")).get(oid, {})
    rows = all_lines(p)
    rows = [r for r in rows if not (r.get("round") == rid and r.get("obs") == oid)]
    n = max([int(r["id"][1:]) for r in all_lines(p) if re.fullmatch(r"L\d+", str(r.get("id")))] + [0]) + 1
    old = next((r for r in all_lines(p) if r.get("round") == rid and r.get("obs") == oid), None)
    title = (rep.get("title") if rep and rep.get("title") else None) or (o["title"] if o else oid)
    seen = (o["fields"].get("看到了什么", "") or next(iter(o["fields"].values()), "")) if o else (rep.get("now") or "")
    exps = (rep or {}).get("exps") or (o["exps"] if o else [])
    row = {
        "id": old["id"] if old else "L%d" % n,
        "round": rid, "obs": oid, "exps": exps, "title": title,
        "seen": seen,
        "check": check.get("mark", "补漏升格" if not o and rep else "?"), "check_note": check.get("numbers", ""),
        "level": level, "why": why.strip(), "at": now(), "via": via, "trashed": False,
    }
    rows.append(row)
    write_jsonl(p.lines, sorted(rows, key=lambda r: int(r["id"][1:])))
    render(p)
    return row


def mark_trashed(p: P, rid: str, eid: Optional[str], value: bool) -> int:
    rows = all_lines(p)
    n = 0
    for r in rows:
        if r.get("round") == rid and (eid is None or eid in (r.get("exps") or [])):
            if eid is not None and len(r.get("exps") or []) > 1 and value:
                r["note"] = "相关实验 %s 已放进回收站，这条线索的证据可能不完整" % eid
                continue
            r["trashed"] = value
            n += 1
    if rows:
        write_jsonl(p.lines, rows)
        render(p)
    return n


def visible(p: P) -> List[Dict[str, Any]]:
    return [r for r in all_lines(p) if not r.get("trashed") and r.get("level") in ("star", "keep")]


DOSSIER_FIELDS = ("想弄清", "数据", "怎么做", "参照", "谁和谁比", "正常应该看到", "看到什么算意外", "局限")


def dossier(p: P, row: Dict[str, Any]) -> str:
    """The whole story of one lead, assembled from the round's files."""
    rid, oid = row["round"], row["obs"]
    d = p.round_dir(rid, include_trash=True)
    o = next((x for x in rounds.parse_observations(read_text(d / "observations.md"))["items"] if x["id"] == oid), None)
    check = rounds.parse_check(read_text(d / "check.md")).get(oid)
    reply = rounds.parse_reply(read_text(d / "reply.md"))["items"].get(oid) if (d / "reply.md").is_file() else None
    plan = rounds.parse_plan(read_text(d / "plan.md")) if (d / "plan.md").is_file() else {"cards": []}
    cards = {c["id"]: c for c in plan["cards"]}
    results = rounds.parse_results(read_text(d / "results.md")) if (d / "results.md").is_file() else {}
    decided = rounds.load_approval(p, rid).get("items", {})
    from .runs import list_runs
    runs = list_runs(p, rid)
    words = re.sub(r"^#.*$", "", read_md(d / "ask.md")[1], flags=re.M).strip()
    L = ["# %s · %s" % (row["id"], row["title"]), "",
         "> %s · 研究员 %s 挑的。**给助手**：这是这条线索的来龙去脉，只作参考、不是前提；设计新实验先独立构思，"
         "研究员点名深挖时才从这里出发。下面的数字只来自 %s 那次运行（探索期通常 1 个种子）。" % (LEVELS[row["level"]], row["at"], rid),
         ""]
    if row.get("why"):
        L += ["## 研究员为什么留", "", row["why"], ""]
    if row.get("note"):
        L += ["> 注意：%s" % row["note"], ""]
    L += ["## 现象：执笔方当时的原始观察（%s %s）" % (rid, oid), "", (o["text"] if o else "（原观察找不到了）"), "",
          "## Codex 的核对", "", (check["text"] if check else "（没有核对）"), "",
          "## 执笔方对核对的回应", "", (reply["text"] if reply else "（没有回应）"), "",
          "## 它来自哪些实验", "", "研究员在 %s 的原话：" % rid, "", "> " + words.replace("\n", "\n> "), ""]
    for eid in row.get("exps") or (o["exps"] if o else []):
        c = cards.get(eid)
        L += ["### %s %s · %s" % (rid, eid, c["title"] if c else "（卡片找不到了）"), ""]
        if c:
            L += ["- **%s**：%s" % (k, c["fields"][k].replace("\n", " ")) for k in DOSSIER_FIELDS if c["fields"].get(k)]
        dec = decided.get(eid)
        if dec:
            L.append("- **研究员的决定**：%s（%s）%s" % (rounds.APPROVAL_STATES.get(dec.get("state"), dec.get("state")),
                                                 dec.get("at", ""), ("：" + dec["note"]) if dec.get("note") else ""))
        for a in rounds.load_answers(p, rid).get(eid, []):
            L += ["- 当时的问题 " + a["question"], "- 研究员回答 " + a["answer"]]
        L += ["", "#### 结果（Codex 只记事实）", "", results[eid]["text"] if eid in results else "（没有结果）", "",
              "#### 运行记录（输出在服务器本机，不在 git 里）", ""]
        mine = [r for r in runs if r.get("exp") == eid]
        L += ["- `%s` · %s · 提交 %s%s · 数据 %s · 命令 `%s`" % (r["dir"], r.get("status"), r.get("git") or "?",
                                                         "（有未提交改动）" if r.get("git_dirty") else "",
                                                         "、".join(r.get("data") or []) or "未声明", r.get("cmd_text", ""))
              for r in mine] or ["- （没有 lab run 记录）"]
        L += ["- 按答复执行 " + r["note"] for r in mine if r.get("decision") and r.get("note")]
        L.append("")
    return "\n".join(L)


def _write_dossiers(p: P, rows: List[Dict[str, Any]]) -> None:
    keep_ids = {r["id"] for r in rows}
    if p.leads.is_dir():
        for f in p.leads.glob("L*.md"):
            if f.stem not in keep_ids:
                f.unlink()   # derived file: the round's own files stay where they are (or in the bin)
    for r in rows:
        try:
            text = dossier(p, r)
        except LabError:
            continue
        path = p.leads / ("%s.md" % r["id"])
        if read_text(path) != text:
            atomic_write(path, text)


def render(p: P) -> None:
    rows = visible(p)
    _write_dossiers(p, rows)
    star = [r for r in rows if r["level"] == "star"]
    keep_ = [r for r in rows if r["level"] == "keep"]
    out = ["# 线索库（研究员挑过的发现）", "",
           "> 给助手：**设计新实验时先独立构思，别先看这里。** 方案初稿写完后再回来对照："
           "只在「和线索库的关系」里写两件事——有没有和某条冲突；有没有两三条连起来能 1+1>2。"
           "除非研究员点名要沿某条深挖，否则这里只是备查，不是前提。每条都可能是错的。", ""]
    for title, group in (("⭐ 值得关注", star), ("📎 留档（备查，低优先）", keep_)):
        out += ["## %s" % title, ""]
        if not group:
            out += ["（暂无）", ""]
        for r in group:
            mark = {"✓": "数字已核对", "✗": "数字有误", "?": "数字未核对"}.get(r.get("check"), "")
            out.append("- **%s** %s（%s %s · %s）→ [来龙去脉](leads/%s.md)" % (r["id"], r["title"], r["round"], r["obs"],
                                                                     mark, r["id"]))
            now_ = _final_wording(p, r)
            if now_:
                out.append("  - 核对之后执笔方的说法：%s" % now_)
            if r.get("why"):
                out.append("  - 研究员为什么留：%s" % r["why"])
            if r.get("note"):
                out.append("  - 注意：%s" % r["note"])
        out.append("")
    atomic_write(p.lines_md, "\n".join(out))


def _final_wording(p: P, r: Dict[str, Any]) -> str:
    try:
        d = p.round_dir(r["round"], include_trash=True)
    except LabError:
        return ""
    if not (d / "reply.md").is_file():
        return ""
    item = rounds.parse_reply(read_text(d / "reply.md"))["items"].get(r["obs"]) or {}
    now_ = item.get("now", "")
    if now_ and item.get("sure"):
        now_ += "（把握：%s）" % item["sure"]
    return now_
