"""Findings (F) and pains (PAIN): the middle of the research funnel (docs/DESIGN_SOUL.md).

* A finding is what an experiment showed that we did not expect. AI writes it; it never carries a
  next step. Only the researcher curates it: star, dismiss, note, promote to a pain.
* A pain is a promoted finding tested against four criteria: verified by experiment, real harm,
  naive fixes are not enough, prior work did not solve it. Only the researcher gives the verdict.
* Human curation is an append-only journal (.research/curation.jsonl). The current state is folded
  from it and rendered to research/HUMAN_FOCUS.md, which every agent reads before working.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import ledger, records
from .util import RHError, as_list, atomic_write, file_lock, find_project, now_iso

OPS = ("star", "unstar", "dismiss", "restore", "note", "promote", "judge")
VERDICTS = {"pending": "待研究员判断", "standing": "立得住", "needs_evidence": "还需补证据",
            "engineering": "工程可解（另存：痛点大+简单方法完美解决也是好文章）", "minor": "不重要"}
SALIENCE = ("low", "normal", "high")
ORIGINS = ("exp", "blind", "lit", "human")
NO_NEXT = ("next", "next_step", "next_steps", "suggestion", "suggestions", "todo", "recommendation", "建议", "下一步")
CRITERIA = (("c1", "实验验证过"), ("c2", "真实场景下后果够大"), ("c3", "简单修复不够（真跑过）"), ("c4", "领域内没解决好"))


# ─── human curation journal ────────────────────────────────────────────────

def _journal(project: Path) -> Path:
    return Path(project) / ".research" / "curation.jsonl"


def journal(project: Path) -> List[Dict[str, Any]]:
    path = _journal(project)
    out = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict) and e.get("op") in OPS and isinstance(e.get("id"), str):
                out.append(e)
    return out


def state(project: Path) -> Dict[str, Dict[str, Any]]:
    """Fold the journal into the current human view per record id."""
    out: Dict[str, Dict[str, Any]] = {}
    for e in journal(project):
        s = out.setdefault(e["id"], {"starred": False, "dismissed": False, "notes": [], "verdict": None,
                                     "promoted_to": None})
        op = e["op"]
        if op == "star":
            s["starred"] = True
        elif op == "unstar":
            s["starred"] = False
        elif op == "dismiss":
            s["dismissed"], s["starred"], s["dismissed_at"] = True, False, e.get("at")
        elif op == "restore":
            s["dismissed"] = False
        elif op == "note":
            s["notes"].append({"at": e.get("at"), "text": e.get("text", "")})
        elif op == "promote":
            s["promoted_to"] = e.get("text")
        elif op == "judge":
            s["verdict"], s["verdict_at"] = e.get("text"), e.get("at")
    return out


def _target_ok(project: Path, rid: str) -> str:
    try:
        kind = records.kind_of(rid)
    except RHError:
        raise RHError("只能整理发现（F）或痛点（PAIN）")
    if kind not in ("finding", "pain"):
        raise RHError("只能整理发现（F）或痛点（PAIN）")
    records.find_record(project, rid)
    return kind


def curate(project: Path, rid: str, op: str, text: str = "", *, via: str = "cli", client: str = "") -> Dict[str, Any]:
    """Human-only. The dashboard has already proven a human is acting (token + same origin)."""
    if not all(isinstance(v, str) for v in (rid, op, text)) or len(text) > 2000 or len(rid) > 40:
        raise RHError("请核对编号、操作和批注，批注最多 2000 字")
    if op not in OPS:
        raise RHError("未知整理操作：%s" % op)
    if via != "dashboard":
        records.require_human("整理发现与痛点（标红、删除、批注、升级、裁决）")
    kind = _target_ok(project, rid)
    text = (text or "").strip()
    if op == "note" and not 1 <= len(text) <= 2000:
        raise RHError("批注请写 1–2000 字")
    if op == "promote" and kind != "finding":
        raise RHError("只有发现可以升为痛点")
    if op == "judge":
        if kind != "pain" or text not in VERDICTS or text == "pending":
            raise RHError("裁决可选：" + ", ".join(v for v in VERDICTS if v != "pending"))
    with file_lock(Path(project) / ".research" / "locks" / "curation.lock"):
        cur = state(project).get(rid, {})
        if cur.get("dismissed") and op != "restore":
            raise RHError("已移至不关心，恢复后才能整理")
        if op == "judge" and text == "standing":
            if not all(c["state"] == "ok" for c in criteria(project, records.load(project, rid)[0])):
                raise RHError("这条痛点还有依据没齐，可选“还需补证据”")
        if op == "promote":
            if cur.get("promoted_to"):
                raise RHError("%s 已升为 %s" % (rid, cur["promoted_to"]))
            # A process interrupted between creating the pain and logging the link can retry.
            linked = [p["id"] for p in records.list_records(project, "pain")
                      if p.get("from_findings") == [rid] and p.get("proposed_by") == "human"]
            text = linked[0] if linked else _promote(project, rid)
        if op == "restore" and not cur.get("dismissed"):
            raise RHError("%s 不在“不关心”列表中" % rid)
        entry = {"at": now_iso(), "id": rid, "op": op, "text": text, "via": via,
                 "by": os.environ.get("USER", "human")}
        if client:
            entry["client"] = client[:200]
        path = _journal(project)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        try:
            if op == "judge":
                records.update(project, rid, fields={"verdict": text}, log="研究员裁决：%s" % VERDICTS[text],
                               human_verdict=True)
        finally:
            _render_focus(project)
    return entry


def _promote(project: Path, fid: str) -> str:
    meta, _, _ = records.load(project, fid)
    pid, _ = records.create(project, "pain", meta.get("title") or fid, {
        "plain": meta.get("plain") or "", "from_findings": [fid], "verified_by": as_list(meta.get("exps")),
        "replicated": meta.get("replicated") or "", "magnitude": meta.get("magnitude") or "",
        "origin": meta.get("origin") or "exp", "proposed_by": "human"})
    return pid


# ─── findings ──────────────────────────────────────────────────────────────

def _check_no_next(fields: Dict[str, Any]) -> None:
    bad = [k for k in fields if str(k).strip().lower() in NO_NEXT]
    if bad:
        raise RHError("发现和痛点不写下一步（%s）。下一步由研究员决定，见 docs/DESIGN_SOUL.md ⑧" % ", ".join(bad))


def _similar_dismissed(project: Path, title: str) -> Optional[Dict[str, Any]]:
    st = state(project)
    norm = re.sub(r"\W+", "", title.lower())
    for r in records.list_records(project, "finding"):
        if not st.get(r["id"], {}).get("dismissed"):
            continue
        other = re.sub(r"\W+", "", str(r.get("title", "")).lower())
        if norm and other and difflib.SequenceMatcher(None, norm, other).ratio() >= 0.75:
            return r
    return None


def new_finding(project: Path, title: str, fields: Dict[str, Any], *, despite: str = "") -> str:
    title = (title or "").strip()
    if len(title) < 6:
        raise RHError("--title 请用一句人话写清发现了什么")
    fields = {k: v for k, v in fields.items() if v not in (None, "", [])}
    _check_no_next(fields)
    if fields.get("salience", "normal") not in SALIENCE:
        raise RHError("--salience 可选 " + "/".join(SALIENCE))
    if fields.get("origin", "exp") not in ORIGINS:
        raise RHError("--origin 可选 " + "/".join(ORIGINS))
    exps = as_list(fields.get("exps"))
    for e in exps:
        ledger.find_exp(project, e)
    if exps:
        first = ledger.load_meta(project, exps[0])
        reg = first.get("expectation")
        if isinstance(reg, dict) and reg.get("at") and reg.get("text") and (
                not first.get("started") or str(reg["at"]) <= first["started"]):
            fields["expected"] = reg["text"]
        else:
            fields["expected"] = "（跑前未登记，事后补写仅供参考）" + str(fields.get("expected") or "")
        fields.setdefault("lens", first.get("lens") or "")
        fields["exps"] = exps
    elif fields.get("expected"):
        fields["expected"] = "（未关联实验，事后补写仅供参考）" + str(fields["expected"])
    dup = _similar_dismissed(project, title)
    if dup and dup["id"] != despite:
        raise RHError("研究员已把相似发现 %s「%s」标为不关心。确有新证据时加 --despite-dismissed %s 并在正文写明新在哪里"
                      % (dup["id"], dup.get("title"), dup["id"]))
    fid, _ = records.create(project, "finding", title, fields)
    if dup:
        records.update(project, fid, log="与已被研究员标为不关心的 %s 相似；新证据见正文" % dup["id"])
    render_focus(project)
    return fid


def board(project: Path) -> Dict[str, Any]:
    """Human-facing view: dismissed items are hidden (recoverable), low-salience items folded."""
    st = state(project)
    shown, folded, dismissed = [], [], []
    for r in records.list_records(project, "finding"):
        if r.get("status") == "malformed":
            continue
        s = st.get(r["id"], {})
        row = {k: r.get(k) for k in ("id", "title", "plain", "status", "exps", "expected", "observed", "surprise",
                                     "lens", "magnitude", "replicated", "origin", "confidence", "salience",
                                     "salience_reason", "created", "author", "_path")}
        row["exps"] = [e for e in as_list(row["exps"]) if isinstance(e, str) and re.fullmatch(r"EXP-\d{3,}", e)]
        if row.get("salience") not in SALIENCE:
            row["salience"] = "normal"
        row.update(starred=bool(s.get("starred")), notes=s.get("notes", []), promoted_to=s.get("promoted_to"))
        if s.get("dismissed"):
            dismissed.append(dict(row, dismissed_at=s.get("dismissed_at")))
        elif row["starred"] or row["notes"] or r.get("salience") != "low":
            shown.append(row)
        else:
            folded.append(row)
    rank = {"high": 0, "normal": 1, "low": 2}
    shown.sort(key=lambda r: (not r["starred"], rank.get(r.get("salience"), 1), str(r.get("created") or "")), reverse=False)
    pains = []
    for p in records.list_records(project, "pain"):
        if p.get("status") == "malformed":
            continue
        s = st.get(p["id"], {})
        pains.append({**{k: p.get(k) for k in ("id", "title", "plain", "status", "from_findings", "abstraction",
                                                 "created", "_path")},
                      "verdict": s.get("verdict") or "pending", "verdict_label": VERDICTS.get(s.get("verdict") or "pending"),
                      "starred": bool(s.get("starred")), "dismissed": bool(s.get("dismissed")), "notes": s.get("notes", []),
                      "criteria": criteria(project, p)})
    for p in pains:
        p["from_findings"] = [f for f in as_list(p["from_findings"]) if isinstance(f, str)
                              and re.fullmatch(r"F\d{3,}", f) and not st.get(f, {}).get("dismissed")]
    pains.sort(key=lambda p: not p["starred"])
    return {"findings": shown, "folded": folded, "dismissed": dismissed,
            "pains": [p for p in pains if not p["dismissed"]], "dismissed_pains": [p for p in pains if p["dismissed"]]}


# ─── pains: the four criteria ──────────────────────────────────────────────

def _exp_ok(project: Path, eid: str) -> bool:
    try:
        if not isinstance(eid, str) or not re.fullmatch(r"EXP-\d{3,}", eid):
            return False
        m = ledger.load_meta(project, eid)
        return m.get("status") == "succeeded" and ledger.human_view(project, m)["category"] != "infra"
    except RHError:
        return False


def criteria(project: Path, p: Dict[str, Any]) -> List[Dict[str, str]]:
    """Each criterion is ok / partial / missing, with a plain-language detail for the dashboard."""
    out = []
    exps = [e for e in as_list(p.get("verified_by")) if isinstance(e, str)]
    good = [e for e in exps if _exp_ok(project, e)]
    if good and str(p.get("replicated") or "").strip():
        out.append(("ok", "%s；复现：%s" % ("、".join(good), p["replicated"])))
    elif good:
        out.append(("partial", "%s 已跑通，但还没在第二个 baseline 或数据集上复现" % "、".join(good)))
    else:
        out.append(("missing", "还没有跑通的对照实验"))
    scen, mag, src = str(p.get("scenario") or "").strip(), str(p.get("magnitude") or "").strip(), as_list(p.get("harm_sources"))
    src = [s for s in src if isinstance(s, dict) and str(s.get("ref") or "").strip() and str(s.get("says") or "").strip()]
    if scen and mag and src:
        out.append(("ok", "%s；%s（依据 %d 条）" % (scen, mag, len(src))))
    elif scen or mag:
        out.append(("partial", "场景或程度已写，%s" % ("缺权威资料佐证" if not src else "场景/程度不完整")))
    else:
        out.append(("missing", "没写在什么真实场景下出问题、坏到什么程度"))
    fixes = [f for f in as_list(p.get("naive_fixes")) if isinstance(f, dict)]
    tested, seen = [], set()
    for f in fixes:
        key = re.sub(r"\W+", "", str(f.get("fix") or "").casefold())
        if key and key not in seen and str(f.get("result") or "").strip() and _exp_ok(project, f.get("exp")):
            tested.append(f)
            seen.add(key)
    if len(tested) >= 2:
        out.append(("ok", "已真跑 %d 种简单修复：%s" % (len(tested), "；".join("%s→%s" % (f.get("fix"), f.get("result")) for f in tested[:4]))))
    elif fixes:
        out.append(("partial", "列了 %d 种简单修复，真跑过 %d 种（至少两种要真跑）" % (len(fixes), len(tested))))
    else:
        out.append(("missing", "还没试领域内外常见的简单修复"))
    prior = [w for w in as_list(p.get("prior_work")) if isinstance(w, dict) and w.get("ref") and w.get("gap")]
    if prior:
        out.append(("ok", "；".join("%s：%s" % (w["ref"], w["gap"]) for w in prior[:3])))
    else:
        out.append(("missing", "没写已有方法为什么没解决好（要有出处）"))
    return [{"key": k, "label": lab, "state": s, "detail": d} for (k, lab), (s, d) in zip(CRITERIA, out)]


def add_item(project: Path, pid: str, field: str, item: Dict[str, Any]) -> None:
    if records.kind_of(pid) != "pain":
        raise RHError("需要痛点编号 PAIN-xxx")
    if field not in ("naive_fixes", "harm_sources", "prior_work"):
        raise RHError("未知的痛点依据")
    records.update(project, pid, add={field: [item]}, log="补充 %s：%s" % (field, json.dumps(item, ensure_ascii=False)))


# ─── HUMAN_FOCUS.md ────────────────────────────────────────────────────────

def render_focus(project: Path) -> str:
    with file_lock(Path(project) / ".research" / "locks" / "curation.lock"):
        return _render_focus(project)


def _render_focus(project: Path) -> str:
    st = state(project)
    titles = {}
    for kind in ("finding", "pain"):
        for r in records.list_records(project, kind):
            titles[r["id"]] = r.get("plain") or r.get("title") or ""
    L = ["# 研究员关注（看板标记自动生成，请勿手改）", "",
         "> AI 每次开工必读。⭐ 标红的优先深挖、优先引用；🗑 标为不关心的不再跟进、不再引用、不要换个说法重新提出。",
         "> 研究员批注是一手意见，权重高于 AI 自己的判断。", ""]
    star = [i for i, s in st.items() if s.get("starred") and not s.get("dismissed") and i in titles]
    noted = [i for i, s in st.items() if s.get("notes") and not s.get("starred") and not s.get("dismissed") and i in titles]
    gone = [i for i, s in st.items() if s.get("dismissed") and i in titles]
    judged = [i for i, s in st.items() if s.get("verdict") and not s.get("dismissed") and i in titles]

    def notes(i: str) -> str:
        ns = st[i].get("notes") or []
        return "".join("\n  - 研究员批注（%s）：%s" % (str(n.get("at", ""))[:10], n.get("text", "")) for n in ns)

    L += ["## ⭐ 标红"] + (["- %s %s%s" % (i, titles[i], notes(i)) for i in sorted(star)] or ["（暂无）"]) + [""]
    L += ["## 📝 有批注"] + (["- %s %s%s" % (i, titles[i], notes(i)) for i in sorted(noted)] or ["（暂无）"]) + [""]
    L += ["## ⚖️ 痛点裁决"] + (["- %s %s → %s" % (i, titles[i], VERDICTS.get(st[i]["verdict"], st[i]["verdict"]))
                              for i in sorted(judged)] or ["（暂无）"]) + [""]
    L += ["## 🗑 不关心（不再跟进）"] + (["- %s %s" % (i, titles[i]) for i in sorted(gone)] or ["（暂无）"]) + [""]
    text = "\n".join(L)
    atomic_write(Path(project) / "research" / "HUMAN_FOCUS.md", text)
    return text


# ─── CLI ───────────────────────────────────────────────────────────────────

def _finding_parser(s: argparse._SubParsersAction) -> None:
    n = s.add_parser("new", help="记录一条发现（实验里看到的、和预期不一样的东西；不写下一步）")
    n.add_argument("--title", required=True, help="一句人话：发现了什么")
    n.add_argument("--plain", help="给看板的更短说法（≤40 字），默认用 title")
    n.add_argument("--exp", action="append", default=[], help="来源实验 EXP-xxx（可重复）")
    n.add_argument("--expected", help="跑之前的预期；不填则取实验登记时的 --expect")
    n.add_argument("--observed", help="实际看到了什么（数值、切片、对照）")
    n.add_argument("--surprise", help="偏差在哪里、有多大")
    n.add_argument("--lens", help="用的体检镜头 ID（rh playbook lenses）")
    n.add_argument("--magnitude", help="影响大小（人话 + 数值）")
    n.add_argument("--replicated", help="在哪些 baseline 或数据集上复现过")
    n.add_argument("--origin", default="exp", choices=ORIGINS, help="exp 实验撞到 / blind 盲想 / lit 文献 / human 研究员")
    n.add_argument("--confidence", default="medium", choices=("low", "medium", "high"))
    n.add_argument("--salience", default="normal", choices=SALIENCE, help="AI 估计的重要性：low 会在看板折叠")
    n.add_argument("--salience-reason", help="为什么这么估计")
    n.add_argument("--related", help="相关记录，逗号分隔")
    n.add_argument("--despite-dismissed", default="", help="明知与某条已被研究员删除的发现相似仍要记录（需新证据）")
    n.add_argument("--json", action="store_true")


def build_parser(kind: str) -> argparse.ArgumentParser:
    name = "finding" if kind == "finding" else "pain"
    p = argparse.ArgumentParser(prog="rh " + name)
    s = p.add_subparsers(dest="action", required=True)
    if kind == "finding":
        _finding_parser(s)
    else:
        n = s.add_parser("new", help="直接登记痛点（通常由研究员在看板把发现“升为痛点”）")
        n.add_argument("--title", required=True)
        n.add_argument("--plain")
        n.add_argument("--from", dest="from_findings", help="来源发现 F00x，逗号分隔")
        n.add_argument("--json", action="store_true")
        for flag, hlp in (("scenario", "② 在什么真实/临床场景下会出问题"), ("magnitude", "② 坏到什么程度（数值）"),
                          ("replicated", "① 在哪些 baseline 或数据集上复现"), ("abstraction", "数学/理论层面的抽象")):
            st = s.add_parser(flag, help=hlp)
            st.add_argument("id")
            st.add_argument("text")
        ev = s.add_parser("verify", help="① 追加验证实验")
        ev.add_argument("id")
        ev.add_argument("exps", nargs="+")
        fx = s.add_parser("fix", help="③ 记录一种简单修复的真跑结果")
        fx.add_argument("id")
        fx.add_argument("--fix", required=True, help="修复办法（如：加强数据增强、换损失、调阈值、常见的跨领域技巧）")
        fx.add_argument("--exp", help="对应实验 EXP-xxx（没跑就不算）")
        fx.add_argument("--result", help="结果（人话 + 数值）")
        fx.add_argument("--source", default="", help="这个修复来自哪里（领域惯例 / 外领域常见做法 / 文献）")
        pr = s.add_parser("prior", help="④ 已有方法及其没解决好的地方")
        pr.add_argument("id")
        pr.add_argument("--ref", required=True, help="CARD:xxx、论文题名或 WR 包编号")
        pr.add_argument("--gap", required=True, help="它没考虑到、或考虑了但没解决好的地方")
        hm = s.add_parser("harm", help="② 追加后果的权威依据（领域顶刊、指南、标准、监管报告）")
        hm.add_argument("id")
        hm.add_argument("--ref", required=True)
        hm.add_argument("--says", required=True, help="这份资料说明了什么后果")
        ck = s.add_parser("check", help="四条标准逐条检查")
        ck.add_argument("id")
        ck.add_argument("--json", action="store_true")
        jd = s.add_parser("judge", help="研究员裁决（仅限研究员本人在终端执行，或在看板操作）")
        jd.add_argument("id")
        jd.add_argument("verdict", choices=[v for v in VERDICTS if v != "pending"])
    ls = s.add_parser("list")
    ls.add_argument("--all", action="store_true", help="含研究员删除的")
    ls.add_argument("--json", action="store_true")
    sh = s.add_parser("show")
    sh.add_argument("id")
    lg = s.add_parser("log")
    lg.add_argument("id")
    lg.add_argument("text")
    stt = s.add_parser("status", help="改科学状态（不是研究员标记）")
    stt.add_argument("id")
    stt.add_argument("status")
    stt.add_argument("--log", required=True, help="为什么改")
    for op, hlp in (("star", "标红（研究员）"), ("unstar", "取消标红（研究员）"), ("dismiss", "不关心（研究员）"),
                    ("restore", "从不关心恢复（研究员）")):
        o = s.add_parser(op, help=hlp)
        o.add_argument("id")
    nt = s.add_parser("note", help="研究员批注")
    nt.add_argument("id")
    nt.add_argument("text")
    if kind == "finding":
        s.add_parser("promote", help="升为痛点（研究员）").add_argument("id")
    s.add_parser("focus", help="重新生成并打印 research/HUMAN_FOCUS.md")
    return p


def main(argv: Optional[List[str]] = None, kind: str = "finding") -> int:
    args = build_parser(kind).parse_args(argv)
    try:
        project = find_project()
        a = args.action
        if a == "new" and kind == "finding":
            fields = {"plain": args.plain or "", "exps": args.exp, "expected": args.expected, "observed": args.observed,
                      "surprise": args.surprise, "lens": args.lens, "magnitude": args.magnitude,
                      "replicated": args.replicated, "origin": args.origin, "confidence": args.confidence,
                      "salience": args.salience, "salience_reason": args.salience_reason,
                      "related": as_list(args.related)}
            fid = new_finding(project, args.title, fields, despite=args.despite_dismissed)
            print(json.dumps({"id": fid}) if args.json else "%s 已记录（只写事实与偏差，不附下一步）" % fid)
        elif a == "new":
            pid, _ = records.create(project, "pain", args.title, {"plain": args.plain or "",
                                                                    "from_findings": as_list(args.from_findings)})
            print(json.dumps({"id": pid}) if args.json else "%s 已登记，用 rh pain check %s 看还缺哪条证据" % (pid, pid))
        elif a in ("scenario", "magnitude", "replicated", "abstraction"):
            records.update(project, args.id, fields={a: args.text}, log="更新 %s" % a)
            print("%s 已更新 %s" % (args.id, a))
        elif a == "verify":
            for e in args.exps:
                ledger.find_exp(project, e)
            records.update(project, args.id, add={"verified_by": args.exps}, log="追加验证实验 " + ", ".join(args.exps))
            print("%s 已追加验证实验" % args.id)
        elif a == "fix":
            if args.exp:
                ledger.find_exp(project, args.exp)
            add_item(project, args.id, "naive_fixes", {"fix": args.fix, "exp": args.exp or "", "result": args.result or "",
                                                       "source": args.source})
            print("%s 已记录简单修复%s" % (args.id, "" if args.exp else "（未关联实验，不计入第③条）"))
        elif a == "prior":
            add_item(project, args.id, "prior_work", {"ref": args.ref, "gap": args.gap})
            print("%s 已记录已有方法" % args.id)
        elif a == "harm":
            add_item(project, args.id, "harm_sources", {"ref": args.ref, "says": args.says})
            print("%s 已记录后果依据" % args.id)
        elif a == "check":
            meta, _, _ = records.load(project, args.id)
            rows = criteria(project, meta)
            if args.json:
                print(json.dumps(rows, ensure_ascii=False, indent=2))
            else:
                sym = {"ok": "✅", "partial": "🟡", "missing": "❌"}
                for r in rows:
                    print("%s %s：%s" % (sym[r["state"]], r["label"], r["detail"]))
        elif a == "judge":
            curate(project, args.id, "judge", args.verdict)
            print("%s 裁决：%s" % (args.id, VERDICTS[args.verdict]))
        elif a == "list":
            b = board(project)
            if kind == "finding":
                rows = b["findings"] + b["folded"] + (b["dismissed"] if args.all else [])
            else:
                rows = b["pains"] + (b["dismissed_pains"] if args.all else [])
            if args.json:
                print(json.dumps(rows, ensure_ascii=False, indent=2, default=str))
            else:
                for r in rows:
                    mark = "⭐" if r.get("starred") else ("🗑" if r.get("dismissed_at") or r.get("dismissed") else "  ")
                    extra = r.get("verdict_label") if kind == "pain" else r.get("salience")
                    print("%s %-9s %-10s %s" % (mark, r["id"], extra or "", r.get("plain") or r.get("title")))
        elif a == "show":
            _, _, p = records.load(project, args.id)
            print(p.read_text(encoding="utf-8"))
            s = state(project).get(args.id)
            if s:
                print("\n## 研究员标记\n" + json.dumps(s, ensure_ascii=False, indent=2))
        elif a == "log":
            records.update(project, args.id, log=args.text)
            print("已记录到 %s" % args.id)
        elif a == "status":
            records.update(project, args.id, fields={"status": args.status}, log=args.log)
            print("%s 状态改为 %s" % (args.id, args.status))
        elif a in ("star", "unstar", "dismiss", "restore", "promote"):
            e = curate(project, args.id, a)
            print("%s %s%s" % (args.id, a, (" → " + e["text"]) if a == "promote" else ""))
        elif a == "note":
            curate(project, args.id, "note", args.text)
            print("%s 已批注" % args.id)
        elif a == "focus":
            print(render_focus(project))
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0
