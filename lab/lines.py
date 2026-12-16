"""Leads ("gradients"): observations the researcher decided to remember.

Only the researcher curates (dashboard or `lab keep` in their own terminal):
  star  ⭐ 值得关注   — kept, shown first, the researcher may say why
  keep  📎 留档       — kept for reference, low priority
  drop  🗑 不要       — recorded so the round counts as curated, never shown to assistants

Nothing here is injected into any prompt.  LINES.md tells assistants to design
independently first and to treat leads as references, never as premises.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .core import P, LabError, atomic_write, norm_item, norm_round, now, read_jsonl, read_text, write_jsonl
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
    if oid not in obs:
        raise LabError("%s 里没有 %s。" % (rid, oid))
    o = obs[oid]
    check = rounds.parse_check(read_text(d / "check.md")).get(oid, {})
    rows = all_lines(p)
    rows = [r for r in rows if not (r.get("round") == rid and r.get("obs") == oid)]
    n = max([int(r["id"][1:]) for r in all_lines(p) if re.fullmatch(r"L\d+", str(r.get("id")))] + [0]) + 1
    old = next((r for r in all_lines(p) if r.get("round") == rid and r.get("obs") == oid), None)
    row = {
        "id": old["id"] if old else "L%d" % n,
        "round": rid, "obs": oid, "exps": o["exps"], "title": o["title"],
        "seen": o["fields"].get("看到了什么", "") or next(iter(o["fields"].values()), ""),
        "check": check.get("mark", "?"), "check_note": check.get("numbers", ""),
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


def render(p: P) -> None:
    rows = visible(p)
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
            out.append("- **%s** %s（%s %s · %s）" % (r["id"], r["title"], r["round"], r["obs"], mark))
            if r.get("why"):
                out.append("  - 研究员为什么留：%s" % r["why"])
            if r.get("note"):
                out.append("  - 注意：%s" % r["note"])
        out.append("")
    atomic_write(p.lines_md, "\n".join(out))
