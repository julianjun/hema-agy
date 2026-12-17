"""Rounds: the human's words → plan → review → approval → results → observations → check.

A round lives in research/rounds/R003/ as plain Markdown files written by the
assistants, plus a few JSON files written only by `lab` itself:

  ask.md            the researcher's words, verbatim (lab new)
  directions.md     Gemini: 2–4 directions when the ask is vague (optional)
  choice.json       which direction the researcher picked (dashboard / lab pick)
  search_brief.md   Gemini: what Codex should look for (optional; `lab check` lints it)
  search.md         Codex: literature + practice search (optional)
  plan.md           Gemini: experiment cards (version 1, then at most version 2)
  plan.v1.md        snapshot of the version Codex reviewed (lab ask codex review)
  review.md         Codex: review of version 1
  approval.json     the researcher's decision per experiment (human only)
  explain.md        Gemini: plain explanations for cards marked "没看懂"
  answers.json      the researcher's answers to Codex's stop-and-ask questions (human only)
  results.md        Codex: facts only, per approved experiment
  observations.md   Gemini: surprises and leads, written before seeing any critique
  check.md          Codex: numbers/bug check of each observation (annotates, never deletes)
  reply.md          Gemini: one reply to the check (concede / keep / push back), then it stops
  trash.json        experiments the researcher binned (lab trash R003 E2)
"""
from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .core import (P, LabError, atomic_write, fields, join_front, load_config, named_section, norm_item,
                   norm_round, now, read_json, read_md, read_text, require_human, sections, short,
                   write_json)

# ── experiment cards ────────────────────────────────────────────────────────

CARD_FIELDS: List[Tuple[str, Tuple[str, ...], bool]] = [
    # (canonical label, accepted prefixes, required)
    ("想弄清", ("想弄清", "目的", "想知道"), True),
    ("数据", ("数据",), True),
    ("怎么做", ("怎么做", "做法"), True),
    ("参照", ("参照", "来源", "学自"), True),
    ("谁和谁比", ("谁和谁比", "比较", "对比"), True),
    ("正常应该看到", ("正常", "预期"), True),
    ("看到什么算意外", ("看到什么算意外", "意外", "反常"), True),
    ("要看的细节", ("要看的细节", "细节", "诊断"), False),
    ("代价", ("代价", "大概多久", "时间", "耗时"), True),
    ("局限", ("局限",), False),
]

BLOCKING_TYPES = ("硬线", "事实错误", "跑不通", "超预算", "偏离原话")
SOFT_TYPES = ("建议", "同行常做", "局限", "理想条件")


def card_fields(text: str) -> Dict[str, str]:
    raw = fields(text)
    out: Dict[str, str] = {}
    for canon, prefixes, _ in CARD_FIELDS:
        for label, value in raw.items():
            if any(label.startswith(px) for px in prefixes):
                out[canon] = value
                break
    return out


def parse_plan(text: str) -> Dict[str, Any]:
    meta, body = _front(text)
    title = ""
    m = re.search(r"^#\s+(.+)$", body, re.M)
    if m:
        title = m.group(1).strip()
    cards = []
    for cid, ctitle, ctext in sections(body, r"E\d+"):
        cards.append({"id": cid, "title": ctitle, "fields": card_fields(ctext), "text": ctext})
    return {
        "meta": meta, "title": title, "cards": cards,
        "version": _int(meta.get("version"), 1),
        "goal": named_section(body, r"这一轮想弄清"),
        "total": named_section(body, r"本轮合计"),
        "response": named_section(body, r"对审稿的回应"),
        "disputes": named_section(body, r"还没谈拢"),
        "lines": named_section(body, r"和线索库的关系|连起来看"),
        "read": named_section(body, r"我亲自读过"),
        "body": body,
    }


def _front(text: str) -> Tuple[Dict[str, str], str]:
    from .core import split_front
    return split_front(text)


def _int(x: Any, default: int) -> int:
    try:
        return int(str(x).strip())
    except (TypeError, ValueError):
        return default


HOURS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(GPU\s*[·・]?\s*小时|GPU\s*[·・]?\s*时|小时|h\b|hours?|分钟|min)", re.I)


def hours_in(text: str) -> Optional[float]:
    m = HOURS_RE.search(text or "")
    if not m:
        return None
    v = float(m.group(1))
    return v / 60.0 if m.group(2).lower() in ("分钟", "min") else v


def lint_plan(p: P, rid: str, plan: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Checks that make the plan readable and keep the hard lines. Returns per-card problems."""
    d = p.round_dir(rid)
    plan = plan or parse_plan(read_text(d / "plan.md"))
    cfg = load_config(p)
    per_card: Dict[str, List[str]] = {}
    warnings: List[str] = []
    verdicts = dataset_verdicts(p)
    for c in plan["cards"]:
        probs = []
        f = c["fields"]
        for canon, _, required in CARD_FIELDS:
            if required and not f.get(canon, "").strip():
                probs.append("缺「%s」" % canon)
        ref = f.get("参照", "")
        if ref and re.fullmatch(r"\s*(无|没有|自创|none)?\s*", ref, re.I):
            probs.append("「参照」要写学自哪篇论文或哪种社区惯例；确实是新做法请标【新做法】并说明理由")
        for name, task, why in _verdict_conflicts(c, verdicts):
            if "【特殊情况】" not in c["text"]:
                warnings.append("%s 用「%s」做%s，但你之前判断过不适合（%s）。要用请在卡片里写【特殊情况】并说明。"
                                % (c["id"], name, task, why or "没写理由"))
        per_card[c["id"]] = probs
    if not plan["cards"]:
        warnings.append("方案里没有实验卡（`## E1 · 标题`）。")
    limit = int(cfg["rounds"]["max_experiments"])
    if len(plan["cards"]) > limit:
        warnings.append("这一轮有 %d 个实验，超过建议的 %d 个。太多你会看不过来。" % (len(plan["cards"]), limit))
    if plan["version"] > 2:
        warnings.append("方案已经是第 %d 版：两边最多来回两轮，请直接拍板。" % plan["version"])
    if (d / "search.md").is_file() and not plan["read"].strip():
        warnings.append("有 Codex 的检索结果，但方案里没写「我亲自读过」：Gemini 至少要亲自读 2–5 篇关键原文的方法和实验部分。")
    pending = []
    if (d / "review.md").is_file():
        review = parse_review(read_text(d / "review.md"))
        pending = response_gaps(plan, review)
        if plan["disputes"].strip() and not all(x in plan["disputes"] for x in ("Codex", "影响", "```")):
            warnings.append("分歧请附双方原意、对判断的影响和一段可复制到新对话的问题。")
        warnings += lint_response(plan, review)
        for gap in pending:
            for eid in gap["cards"]:
                if eid in per_card:
                    per_card[eid].append(gap["message"])
    total = 0.0
    known = True
    for c in plan["cards"]:
        h = hours_in(c["fields"].get("代价", ""))
        if h is None:
            known = False
        else:
            total += h
    return {"pending": pending, "cards": per_card, "warnings": warnings, "hours": round(total, 1) if plan["cards"] else 0.0,
            "hours_complete": known, "ok": not any(per_card.values())}


def _verdict_conflicts(card: Dict[str, Any], verdicts: Dict[str, Any]):
    data_text = card["fields"].get("数据", "") + "\n" + card["text"]
    for key, v in verdicts.items():
        names = [v.get("name") or key] + list(v.get("aliases") or [])
        if not any(n and n.lower() in data_text.lower() for n in names):
            continue
        for task, tv in (v.get("tasks") or {}).items():
            if tv.get("ok") is False and task in card["text"]:
                yield (v.get("name") or key, task, tv.get("why", ""))


def dataset_verdicts(p: P) -> Dict[str, Any]:
    return read_json(p.verdicts, {}) or {}


# ── review ──────────────────────────────────────────────────────────────────

OBJ_RE = re.compile(r"^###[ \t]+(R\d+)[ \t]*[\[【]([^\]】\n]+)[\]】][ \t]*(.*)$", re.M)


def parse_review(text: str) -> Dict[str, Any]:
    meta, body = _front(text)
    objs = []
    hits = list(OBJ_RE.finditer(body))
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(body)
        nxt = re.search(r"^##\s", body[m.end():end], re.M)
        if nxt:
            end = m.end() + nxt.start()
        typ = m.group(2).strip()
        objs.append({"id": m.group(1), "type": typ, "title": m.group(3).strip(),
                     "blocking": typ in BLOCKING_TYPES, "text": body[m.end():end].strip()})
    return {"meta": meta, "objections": objs,
            "strengths": named_section(body, r"值得做的地方"),
            "limits": named_section(body, r"记为局限"),
            "facts": named_section(body, r"顺手核实|核实的事实"),
            "verify": named_section(body, r"逐卡核实"),
            "plan_version": _int(meta.get("plan_version"), 1), "body": body}


NO_REPLY_TYPES = ("局限", "理想条件")


def needs_response(review: Optional[Dict[str, Any]]) -> bool:
    """Gemini answers every objection except plain limitations (those go straight into the card)."""
    return bool(review) and any(o["type"] not in NO_REPLY_TYPES for o in review["objections"])


def lint_review(p: P, text: str) -> List[str]:
    cfg = load_config(p)
    r = parse_review(text)
    probs = []
    if not r["strengths"].strip():
        probs.append("先写「值得做的地方」：这个方案好在哪里。")
    if not r["verify"].strip():
        probs.append("写「逐卡核实」：把方案里能核实的说法（论文怎么做的、数据集有多少、预期的量级）逐条核实，标 ✓ / ✗ / ?。")
    blocking = [o for o in r["objections"] if o["blocking"]]
    limit = int(cfg["rounds"]["max_blocking_objections"])
    if len(blocking) > limit:
        probs.append("会拦住方案的意见最多 %d 条（现在 %d 条）：只留最要紧的，其余改成【建议】。" % (limit, len(blocking)))
    for o in r["objections"]:
        if o["type"] not in BLOCKING_TYPES + SOFT_TYPES:
            probs.append("%s 的类型「%s」不在允许范围：%s。" % (o["id"], o["type"], " / ".join(BLOCKING_TYPES + SOFT_TYPES)))
        if o["blocking"] and not re.search(r"依据", o["text"]):
            probs.append("%s 会拦住方案，必须写「依据」（文件、命令输出、链接或论文）。" % o["id"])
        if o["blocking"] and not re.search(r"(?:建议怎么改|改法|建议)[* ]*[:：][ \t]*\S", o["text"]):
            probs.append("%s 请写建议怎么改，保留原问题。" % o["id"])
        if o["type"] == "同行常做" and not re.search(r"https?://|arxiv|doi|\d{4}", o["text"], re.I):
            probs.append("%s 说同行常做，要举出一篇同行论文。" % o["id"])
    return probs


JUDGMENTS = (("挑刺", "pushback"), ("仍成立", "keep"), ("我的点", "keep"), ("我错了", "wrong"), ("无异议", "agree"),
             ("同意", "agree"))


def judgment_of(text: str) -> str:
    for word, kind in JUDGMENTS:
        if word in (text or ""):
            return kind
    return ""


def balance_note(kinds: List[str], what: str) -> str:
    """Say it out loud when one side simply gave in, or simply dug in: the researcher should look."""
    real = [k for k in kinds if k in ("pushback", "keep", "wrong")]
    if len(real) < 2:
        return ""
    if all(k == "wrong" for k in real):
        return "执笔方对%s全部认错（%d 条），可展开查看各条理由。" % (what, len(real))
    if all(k == "pushback" for k in real):
        return "执笔方把%s全部判为挑刺（%d 条），可展开查看各条理由。" % (what, len(real))
    return ""


def response_gaps(plan, review):
    """Check the response, never the author's choice. Scope gaps to the cited cards."""
    if not review or plan["version"] < 2:
        return []
    rows = {}
    for line in plan["response"].splitlines():
        cols = [v.strip().strip("*") for v in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        match = re.match(r"(R\d+)(?!\d)", cols[0])
        if match:
            rows.setdefault(match[1], []).append(cols)
    gaps = []
    for o in review["objections"]:
        if o["type"] in NO_REPLY_TYPES:
            continue
        oid = o["id"]
        matches = rows.get(oid, [])
        row = matches[0] if matches else []
        if not row:
            msg = "对审稿的回应漏了 %s（%s）" % (oid, short(o["title"], 36))
        elif len(matches) != 1 or len(row) != 5 or judgment_of(row[1]) not in ("wrong", "pushback", "keep") or \
                row[3] not in ("采纳", "改良后采纳", "部分采纳", "不采纳") or \
                any(v in ("", "-", "…", "……", "待补", "TODO") for v in (row[2], row[4])):
            msg = "%s 需要一行完整的判断、理由、对改法的取舍和最终处理" % oid
        else:
            continue
        scope = re.search(r"涉及(?:实验)?[* ]*[:：][ \t]*(.+)", o["text"])
        where = scope[1] if scope else o["title"]
        ids = sorted(set(re.findall(r"(?<![A-Za-z0-9])E\d+", where)))
        if "全轮" in where:
            ids = [c["id"] for c in plan["cards"]]
        gaps.append({"id": oid, "message": msg, "cards": ids})
    return gaps


def lint_response(plan, review):
    if not review or plan["version"] < 2:
        return []
    probs = [g["message"] for g in response_gaps(plan, review)]
    kinds = [judgment_of(line.strip().strip("|").split("|")[1])
             for line in plan["response"].splitlines() if re.match(r"^\s*\|\s*R\d+.*\|", line)
             and "|" in line.strip().strip("|")]
    note = balance_note(kinds, "审稿意见")
    return probs + ([note] if note else [])


# ── results, observations, checks ───────────────────────────────────────────

FINAL_STATES = ("失败", "完成", "部分完成", "没跑", "停下问你", "放弃")


def _subsections(sec: str) -> Tuple[str, Dict[str, str]]:
    parts = re.split(r"^###[ \t]+(.+)$", sec, flags=re.M)
    if len(parts) == 1:
        return sec, {}
    return parts[0].strip(), {k.strip(): v.strip() for k, v in zip(parts[1::2], parts[2::2])}


def _parse_figures(text: str) -> List[Dict[str, Any]]:
    figures = []
    for line in text.splitlines():
        m = re.fullmatch(r"\s*[-*+]\s+\[([^\]]+)\]\(([^)#]+?)(?:#page=([1-9][0-9]*))?\)"
                         r"\s*(?:(?:—|--|：|:|-)\s*(.*))?", line)
        if m:
            title, path, page, caption = m.groups()
            figures.append({"title": title.strip(), "path": path.strip(), "page": int(page) if page else None,
                            "caption": (caption or "").strip()})
    return figures


def parse_results(text: str) -> Dict[str, Dict[str, Any]]:
    _, body = _front(text)
    out = {}
    for eid, title, sec in sections(body, r"E\d+"):
        header, subs = _subsections(sec)
        f = fields(header)
        get = lambda pre: next((v for k, v in f.items() if k.startswith(pre)), "")  # noqa: E731
        state = ""
        for k, v in f.items():
            if k.startswith("状态"):
                state = v.split("。")[0].strip()
        out[eid] = {"title": title, "state": state, "question": get("问你"), "fields": f, "text": sec,
                    "summary": get("一句话摘要"), "diff": get("和方案不一样"), "expect": get("对照跑前预期"),
                    "core_md": subs.get("核心结果") or subs.get("主要数字", ""),
                    "figures": _parse_figures(subs.get("精选图表与实拍样例") or subs.get("精选图表", "")),
                    "details_md": subs.get("工程与复现细节") or subs.get("细节与复现", ""),
                    "final": any(state.startswith(s) for s in FINAL_STATES)}
    return out


def parse_observations(text: str) -> Dict[str, Any]:
    meta, body = _front(text)
    obs = []
    for oid, title, sec in sections(body, r"O\d+"):
        f = fields(sec)
        exps = sorted(set(re.findall(r"(?<![A-Za-z0-9])E\d+", next((v for k, v in f.items() if k.startswith("涉及")), "") or sec)))
        sure = next((v for k, v in f.items() if k.startswith("把握")), "")
        obs.append({"id": oid, "title": title, "fields": f, "text": sec, "exps": exps, "sure": sure})
    return {"meta": meta, "items": obs, "nothing": named_section(body, r"没发现|这轮没|本轮没"),
            "note": named_section(body, r"给研究员的话"), "body": body}


def parse_check(text: str) -> Dict[str, Dict[str, Any]]:
    _, body = _front(text)
    out = {}
    for oid, title, sec in sections(body, r"O\d+"):
        f = fields(sec)
        nums = next((v for k, v in f.items() if k.startswith("数字")), "")
        bug = next((v for k, v in f.items() if k.startswith("可能是") or "bug" in k.lower()), "")
        claim = next((v for k, v in f.items() if k.startswith("说法")), "")
        one = next((v for k, v in f.items() if k.startswith("一句话")), "")
        mark = nums[:1] if nums[:1] in ("✓", "✗") else "?"
        out[oid] = {"numbers": nums, "bug": bug, "claim": claim, "one": one, "mark": mark, "text": sec}
    return out


def lint_check(obs: Dict[str, Any], checks: Dict[str, Dict[str, Any]]) -> List[str]:
    probs = []
    for o in obs["items"]:
        if "回收站" in o["title"]:
            continue
        c = checks.get(o["id"])
        if not c:
            probs.append("核对漏了 %s。" % o["id"])
            continue
        for label, value in (("数字", c["numbers"]), ("可能是 bug", c["bug"]), ("说法", c["claim"])):
            v = (value or "").strip()
            if not v or v in ("……", "…", "-", "待补", "TODO"):
                probs.append("%s 缺「%s」。" % (o["id"], label))
            elif label == "数字" and (v[0] not in "✓✗?？" or (v[0] in "✓✗" and not v[1:].strip())):
                probs.append("%s 的数字请标 ✓ / ✗ / ? 并附核对依据或更正值。" % o["id"])
            elif "?" in v[:2] or "？" in v[:2]:
                if len(re.sub(r"[?？\s（）()：:]", "", v)) < 6:
                    probs.append("%s 的「%s」标了 ?，要写为什么查不了、要什么才能查。" % (o["id"], label))
    return probs


def parse_check_missed(text: str) -> str:
    _, body = _front(text)
    return named_section(body, r"可能漏掉的线索")


def parse_reply(text: str) -> Dict[str, Any]:
    meta, body = _front(text)
    out = {}
    for oid, title, sec in sections(body, r"O\d+"):
        header, subs = _subsections(sec)
        f = fields(header)
        get = lambda pre: next((v for k, v in f.items() if k.startswith(pre)), "")  # noqa: E731
        judge = get("判断")
        exps = sorted(set(re.findall(r"(?<![A-Za-z0-9])E\d+", get("涉及") or sec)))
        out[oid] = {"judgment": judge, "kind": judgment_of(judge), "reply": get("回应"), "now": get("现在的说法"),
                    "sure": get("现在的把握"), "next": get("下一步"), "text": sec, "title": title, "exps": exps,
                    "header": header, "final_md": subs.get("最终完整表述") or subs.get("完整表述", ""),
                    "figures": _parse_figures(subs.get("关键证据图") or subs.get("证据图", ""))}
    return {"meta": meta, "items": out, "note": named_section(body, r"给研究员的话"),
            "missed": named_section(body, r"对\s*Codex\s*补充候选的取舍|对补充候选的取舍"), "body": body}


def lint_reply(obs: Dict[str, Any], checks: Dict[str, Dict[str, Any]], reply: Dict[str, Any]) -> List[str]:
    probs = []
    kinds = []
    for o in obs["items"]:
        if o["id"] not in checks or "回收站" in o["title"]:
            continue
        r = reply["items"].get(o["id"])
        if not r:
            probs.append("回应漏了 %s。" % o["id"])
            continue
        if not r["kind"]:
            probs.append("%s 的「判断」写成：挑刺 / 对方说得对但我的点仍成立 / 我错了 / 无异议。" % o["id"])
        if not r["reply"].strip() or not r["now"].strip():
            probs.append("%s 请写回应理由和现在的说法，保留原观察。" % o["id"])
        if checks[o["id"]]["mark"] != "✗":
            kinds.append(r["kind"])
    note = balance_note(kinds, "数字没错的那些核对意见")
    if note:
        probs.append(note)
    return probs


# ── approvals (human only) ─────────────────────────────────────────────────

APPROVAL_STATES = {"approved": "批准", "hold": "暂缓", "confused": "没看懂", "dropped": "不做"}


def load_approval(p: P, rid: str) -> Dict[str, Any]:
    d = p.round_dir(rid, include_trash=True)
    return read_json(d / "approval.json", {}) or {"items": {}, "history": []}


def decide(p: P, rid: str, decisions: Dict[str, Tuple[str, str]], via: str,
           displayed: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """decisions: {E1: (state, note)}. Called by the dashboard or by `lab approve` after require_human."""
    d = p.round_dir(rid)
    plan = parse_plan(read_text(d / "plan.md"))
    ids = {c["id"] for c in plan["cards"]}
    lint = lint_plan(p, rid, plan)
    ap = load_approval(p, rid)
    for eid, (state, note) in decisions.items():
        eid = norm_item(eid, "E")
        if eid not in ids:
            raise LabError("方案里没有 %s。" % eid)
        if state not in APPROVAL_STATES:
            raise LabError("未知决定：%s" % state)
        if state == "approved" and eid in trashed_exps(p, rid):
            raise LabError("%s 已收起，不能批准。" % eid)
        if state == "approved" and lint["cards"].get(eid):
            raise LabError("%s 还不能批准：%s。请让 Gemini 补全卡片。" % (eid, "；".join(lint["cards"][eid])))
        card = next(c for c in plan["cards"] if c["id"] == eid)
        if displayed is not None and displayed.get(eid) != card_hash(card):
            raise LabError("%s 在你打开看板后已改动，请刷新并重看该卡。" % eid)
        previous = ap["items"].get(eid, {})
        if (previous.get("state"), previous.get("note"), previous.get("card")) == (state, note or "", card_hash(card)):
            continue
        if state == "approved" and previous.get("state") == "approved" and previous.get("card") != card_hash(card):
            ap["history"].append({"exp": eid, "at": now(), "state": "revised",
                                  "before": previous.get("snapshot"), "after": card["title"] + "\n" + card["text"]})
        ap["items"][eid] = {"state": state, "note": note or "", "at": now(), "via": via,
                            "plan_version": plan["version"], "card": card_hash(card),
                            "snapshot": card["title"] + "\n" + card["text"] if state == "approved" else "",
                            "explanation": explanation(d, eid) if state == "confused" else ""}
        ap["history"].append({"exp": eid, "state": state, "note": note or "", "at": now(), "via": via})
    ap["plan_version"] = plan["version"]
    write_json(d / "approval.json", ap)
    return ap


def card_hash(card: Dict[str, Any]) -> str:
    """Fingerprint of what the researcher actually read: any later edit to the card voids the decision."""
    text = re.sub(r"\s+", " ", card["title"] + "\n" + card["text"]).strip()
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def decisions(p: P, rid: str) -> Dict[str, Dict[str, Any]]:
    """Current decisions, with `changed: True` when the card was edited after the researcher decided."""
    d = p.round_dir(rid, include_trash=True)
    ap = load_approval(p, rid)
    plan = parse_plan(read_text(d / "plan.md")) if (d / "plan.md").is_file() else {"cards": []}
    cards = {c["id"]: c for c in plan["cards"]}
    out = {}
    for eid, v in ap.get("items", {}).items():
        v = dict(v)
        card = cards.get(eid)
        v["changed"] = card is None or (v.get("card") not in (None, card_hash(card)))
        out[eid] = v
    return out


def approved(p: P, rid: str) -> List[str]:
    """Approved, card unchanged since approval, and not binned."""
    binned = trashed_exps(p, rid)
    return [e for e, v in sorted(decisions(p, rid).items(), key=lambda kv: _int(kv[0][1:], 0))
            if v.get("state") == "approved" and not v["changed"] and e not in binned]


# ── answers to Codex's stop-and-ask questions (human only) ─────────────────

def _qhash(question: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", question or "").strip().encode("utf-8")).hexdigest()[:10]


def load_answers(p: P, rid: str) -> Dict[str, List[Dict[str, Any]]]:
    d = p.round_dir(rid, include_trash=True)
    return read_json(d / "answers.json", {}) or {}


def answered(p: P, rid: str, eid: str, question: str) -> bool:
    rows = load_answers(p, rid).get(eid) or []
    return (bool(rows) and rows[-1].get("q") == _qhash(question)
            and rows[-1].get("card") in (None, load_approval(p, rid)["items"].get(eid, {}).get("card")))


def answer(p: P, rid: str, eid: str, text: str, via: str) -> Dict[str, Any]:
    """Called by the dashboard or by `lab answer` after require_human."""
    rid, eid = norm_round(rid), norm_item(eid, "E")
    d = p.round_dir(rid)
    res = parse_results(read_text(d / "results.md")).get(eid)
    if not res or not res["state"].startswith("停下问你"):
        raise LabError("%s 现在没有在问你问题。" % eid)
    if not res["question"].strip():
        raise LabError("Codex 还没写清问题，请先补上「问你」。")
    if not (text or "").strip():
        raise LabError("写上你的回答。")
    all_ = load_answers(p, rid)
    row = {"number": len(all_.get(eid, [])) + 1, "card": load_approval(p, rid)["items"].get(eid, {}).get("card"), "q": _qhash(res["question"]), "question": res["question"], "answer": text.strip(), "at": now(), "via": via}
    all_.setdefault(eid, []).append(row)
    write_json(d / "answers.json", all_)
    return row


# ── trash (human only) ─────────────────────────────────────────────────────

def trashed_exps(p: P, rid: str) -> Dict[str, Any]:
    try:
        d = p.round_dir(rid, include_trash=True)
    except LabError:
        return {}
    return read_json(d / "trash.json", {}) or {}


def trash_round(p: P, rid: str, why: str) -> Path:
    rid = norm_round(rid)
    src = p.round_dir(rid)
    dst = p.trash / rid
    if dst.exists():
        raise LabError("回收站里已经有 %s。" % rid)
    p.trash.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    write_json(dst / "trashed.json", {"why": why, "at": now()})
    from . import lines
    lines.mark_trashed(p, rid, None, True)
    return dst


def restore_round(p: P, rid: str) -> Path:
    rid = norm_round(rid)
    src = p.trash / rid
    if not src.is_dir():
        raise LabError("回收站里没有 %s。" % rid)
    dst = p.rounds / rid
    if dst.exists():
        raise LabError("%s 已经存在。" % rid)
    shutil.move(str(src), str(dst))
    try:
        (dst / "trashed.json").unlink()
    except OSError:
        pass
    from . import lines
    lines.mark_trashed(p, rid, None, False)
    return dst


STUB = "> 🗑 {eid} 已被研究员放进回收站（{at}）：{why}。原内容在 research/trash/{rid}-{eid}.md，后续设计不要参考它。"


def trash_exp(p: P, rid: str, eid: str, why: str) -> None:
    """Move every section about one experiment out of the round so no assistant reads it again."""
    rid, eid = norm_round(rid), norm_item(eid, "E")
    d = p.round_dir(rid)
    moved: List[str] = []
    for name, pattern in (("results.md", r"E\d+"), ("observations.md", r"O\d+"), ("check.md", r"O\d+"),
                          ("reply.md", r"O\d+")):
        path = d / name
        if not path.is_file():
            continue
        text = read_text(path)
        meta, body = _front(text)
        obs_ids = set()
        if name == "observations.md":
            for o in parse_observations(text)["items"]:
                if o["exps"] == [eid]:
                    obs_ids.add(o["id"])
        if name in ("check.md", "reply.md"):
            obs_ids = set(trashed_exps(p, rid).get(eid, {}).get("observations", []))
        if name == "reply.md":
            obs_ids.update(oid for oid, r in parse_reply(text)["items"].items() if r["exps"] == [eid])
        new_body = body
        for sid, title, sec in sections(body, pattern):
            hit = (sid == eid) if pattern == r"E\d+" else (sid in obs_ids)
            if hit:
                block = re.search(r"^##\s+%s\b.*?(?=^##\s|\Z)" % re.escape(sid), new_body, re.M | re.S)
                if block:
                    moved.append("<!-- from %s -->\n%s" % (name, block.group(0).rstrip()))
                    new_body = new_body.replace(block.group(0), "## %s · （已放进回收站）\n\n%s\n\n" % (
                        sid, STUB.format(eid=eid, at=now(), why=why or "没写原因", rid=rid)), 1)
        if new_body != body:
            atomic_write(path, join_front(meta, new_body))
        if name == "observations.md":
            t = trashed_exps(p, rid)
            t.setdefault(eid, {})["observations"] = sorted(obs_ids)
            write_json(d / "trash.json", t)
    t = trashed_exps(p, rid)
    t.setdefault(eid, {}).update({"why": why, "at": now()})
    write_json(d / "trash.json", t)
    p.trash.mkdir(parents=True, exist_ok=True)
    atomic_write(p.trash / ("%s-%s.md" % (rid, eid)),
                 "# %s %s（回收站）\n\n原因：%s\n\n%s\n" % (rid, eid, why or "没写", "\n\n".join(moved)))
    from . import lines
    lines.mark_trashed(p, rid, eid, True)


# ── search briefs (Gemini → Codex) and the hidden recall check ─────────────

def lint_brief(text: str) -> Tuple[List[str], List[str]]:
    """A brief Codex can search well from. Errors block `lab ask codex search`; warnings are advice."""
    _, body = _front(text)
    errors, warns = [], []
    why = named_section(body, r"这次检索要支撑")
    qs = named_section(body, r"要回答的问题")
    routes = named_section(body, r"方向")
    if not why.strip():
        errors.append("写「这次检索要支撑什么决定」：查完要决定什么（Codex 靠它判断哪些细节要读深）")
    if not re.search(r"^\s*[-*\d]", qs, re.M):
        errors.append("写「要回答的问题」，一条一个，并注明要读多深（摘要就够 / 要实验设置 / 要附录和代码）")
    elif not re.search(r"摘要|实验设置|附录|全文|代码", qs):
        warns.append("「要回答的问题」没注明要读多深：Codex 会默认只看摘要")
    for label in ("相邻", "别的领域"):
        m = re.search(r"%s[^：:\n]*[：:]\s*(\S.*)$" % label, routes, re.M)
        if not m or re.fullmatch(r"[（(]?…*[)）]?|无|没有", m.group(1).strip()):
            errors.append("「方向」里「%s」那一路要写具体的说法或关键词（别只盯着本领域）" % label)
    if not named_section(body, r"我已经知道").strip():
        warns.append("没写「我已经知道的」：Codex 会重复找你已知的，也没法替你核实凭记忆的那几篇")
    return errors, warns


def recall_titles(p: P, key: str) -> List[str]:
    return list((read_json(p.recall / ("%s.json" % key), {}) or {}).get("titles", []))


def set_recall(p: P, key: str, titles: List[str]) -> None:
    titles = [t.strip() for t in titles if t.strip()]
    if not titles:
        raise LabError("写上几篇应该能搜到的论文题目。")
    write_json(p.recall / ("%s.json" % key), {"titles": titles, "at": now()})


def recall_report(p: P, key: str, text: str) -> Optional[Dict[str, Any]]:
    """How many of the papers Gemini expected did Codex actually find?  (Codex never sees the list.)"""
    titles = recall_titles(p, key)
    if not titles:
        return None
    from .lit import norm
    hay, low = norm(text), (text or "").lower()
    found, missed = [], []
    for t in titles:
        words = [w for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 3]
        hit = bool(norm(t)) and norm(t) in hay
        if not hit and words:
            hit = sum(w in low for w in words) / len(words) >= 0.8
        (found if hit else missed).append(t)
    return {"total": len(titles), "found": found, "missed": missed}


def describe_recall(r: Optional[Dict[str, Any]]) -> str:
    if not r:
        return ""
    s = "召回检查：Gemini 预先列的 %d 篇里搜到 %d 篇" % (r["total"], len(r["found"]))
    if r["missed"]:
        s += "；没搜到：%s（可能检索词偏了，也可能题目本来就记错了）" % "；".join(r["missed"])
    return s


# ── where is each round? ───────────────────────────────────────────────────

def list_rounds(p: P, include_trash: bool = False) -> List[str]:
    out = []
    for base in ([p.rounds] + ([p.trash] if include_trash else [])):
        if base.is_dir():
            out += [d.name for d in base.iterdir() if d.is_dir() and re.fullmatch(r"R\d{3}", d.name)]
    return sorted(set(out))


def next_round_id(p: P) -> str:
    ids = list_rounds(p, include_trash=True)
    n = max([int(i[1:]) for i in ids] + [0]) + 1
    return "R%03d" % n


def new_round(p: P, words: str, who: str = "研究员", from_lead: str = "") -> str:
    if not words.strip():
        raise LabError("把你的原话写进来：lab new \"我想看看……\"")
    tail = ""
    if from_lead:
        from . import lines
        from_lead = norm_item(from_lead, "L")
        if from_lead not in {r["id"] for r in lines.visible(p)}:
            raise LabError("线索库里没有 %s（或它已经进了回收站）。" % from_lead)
        tail = ("\n\n> 研究员点名沿线索 %s 深挖。它的来龙去脉（当时的实验、结果、核对）在 research/leads/%s.md。\n"
                % (from_lead, from_lead))
    rid = next_round_id(p)
    d = p.rounds / rid
    d.mkdir(parents=True)
    atomic_write(d / "ask.md", "---\nround: %s\nat: %s\nby: %s\n%s---\n# %s · 你的原话\n\n%s%s\n"
                 % (rid, now(), who, ("from: %s\n" % from_lead) if from_lead else "", rid, words.strip(), tail))
    return rid


def explanation(d, eid):
    parts = re.findall(r"^##[ \t]+讲解[ \t]*(.*)$([\s\S]*?)(?=^##[ \t]|\Z)", read_text(d / "explain.md"), re.M)
    return _qhash("\n".join(body.strip() for title, body in parts if eid in re.findall(r"E\d+", title)))


def reminders(p, rid, records=None):
    from .runs import data_mismatch, list_runs
    cards = {c["id"]: c for c in parse_plan(read_text(p.round_dir(rid) / "plan.md"))["cards"]}
    results = parse_results(read_text(p.round_dir(rid) / "results.md"))
    answers = load_answers(p, rid)
    notes = {}
    for run in list_runs(p, rid) if records is None else records:
        if run.get("data_warning"):
            card = cards.get(run["exp"])
            warning = run["data_warning"]
            # Older runs checked only the first line, missing nested dataset lists.
            if card and run.get("card") == card_hash(card) and run.get("data"):
                warning = data_mismatch(p, run["data"], card["text"])
            if warning:
                prior = notes.get(run["exp"], "")
                if warning not in prior:
                    notes[run["exp"]] = (prior + " " + run.get("run", "") + " " + warning).strip()
    for eid, x in results.items():
        if eid in answers and x["final"] and not x["state"].startswith("停下问你"):
            change = x["fields"].get("和方案不一样的地方", "")
            if change.strip() in ("", "无", "无变化"):
                notes[eid] = notes.get(eid, "") + " 请简记收到回答后怎么做的，没改也写一句。"
    return notes


def ready_results(p, rid):
    d = p.round_dir(rid)
    ok = approved(p, rid)
    return {e: x for e, x in parse_results(read_text(d / "results.md")).items()
            if e in ok and x["state"].startswith(("完成", "部分完成", "失败"))}


def result_tags(results):
    return {e: e + "@" + _qhash(x["title"] + "\n" + x["text"]) for e, x in results.items()}


def unseen(results, obs):
    # Explicit fingerprints also cover experiments that yielded no interesting observation.
    seen = obs["meta"].get("seen", "").split()
    if seen:
        return [e for e, tag in result_tags(results).items() if tag not in seen]
    covered = {e for o in obs["items"] if "回收站" not in o["title"] for e in o["exps"]}
    return [e for e in results if e not in covered]


def facts(p, rid, results=None):
    """Restricted first read. Exclude reviewer comments, decisions and other interpretations."""
    d = p.round_dir(rid)
    plan = parse_plan(read_text(d / "plan.md"))
    if results is None:
        results = ready_results(p, rid)
    obs = parse_observations(read_text(d / "observations.md"))
    pending = unseen(results, obs)
    used = {o["id"] for o in obs["items"]}
    used.update(parse_reply(read_text(d / "reply.md"))["items"])
    first = max([int(oid[1:]) for oid in used] + [0]) + 1
    lines = [read_md(d / "ask.md")[1], "待看结果 " + ("、".join(pending) or "无"),
             "新增观察从 O%d 开始，读完后在 observations.md 文件头保留以下一行" % first,
             "seen: " + " ".join(result_tags(results).values())]
    for c in plan["cards"]:
        e = c["id"]
        if e not in results:
            continue
        lines.append("## %s · %s" % (e, c["title"]))
        lines.extend("- **%s**：%s" % (key, value) for key, value in c["fields"].items())
        lines.extend("- **%s**：%s" % (k, v) for k, v in results[e]["fields"].items()
                     if k.startswith(("状态", "一句话摘要", "跑法", "和方案不一样", "主要数字", "分组", "诊断材料", "对照跑前预期",
                                      "结果", "原始输出", "样本", "失败", "实际", "指标", "对照结果")))
        result = results[e]
        if result.get("core_md"):
            lines.append("### 核心结果\n" + result["core_md"])
        for fig in result.get("figures", []):
            page = "#page=%d" % fig["page"] if fig["page"] else ""
            lines.append("- [%s](%s%s) %s" % (fig["title"], fig["path"], page, fig["caption"]))
        # Keep the same pointers to raw evidence after moving them into the drawer.
        lines.extend("- **%s**：%s" % (k, v) for k, v in fields(result.get("details_md", "")).items()
                     if k.startswith(("跑法", "分组", "诊断材料", "原始输出")))
    return "\n\n".join(lines)


def candidate_ids(text):
    return re.findall(r"^###[ \t]+(M\d+)\b", parse_check_missed(text), re.M)


def decision_rows(text):
    """Match a candidate only in the first column, never a mention in another reason."""
    rows = {}
    for line in text.splitlines():
        cells = [x.strip().replace("**", "") for x in line.strip().strip("|").split("|")]
        match = re.match(r"(M\d+)\b", cells[0])
        if match and len(cells) >= 3 and cells[2] and re.search("采纳|并入|合并", cells[1]):
            rows[match[1]] = line
    return rows


def final_gaps(oid, r, results, exps):
    body = r["final_md"].strip()
    if not body or body == r["now"].strip() or body in ("待补", "TODO", "……"):
        return ["%s 缺独立的「最终完整表述」，不能只交摘要。" % oid]
    gaps = []
    related = [results[e] for e in (r["exps"] or exps) if e in results]
    if any(x["core_md"] for x in related):
        for part in ("核心事实", "为什么反常", "解释与边界", "对课题意味着什么"):
            if part not in body:
                gaps.append("%s 终稿缺「%s」。" % (oid, part))
        if not r["exps"]:
            gaps.append("%s 缺「涉及」的实验编号。" % oid)
        if any("|" in x["core_md"] for x in related) and not re.search(
                r"^\|[^\n]+\|\s*\n\|[ :|-]+\|\s*\n\|[^\n]+\|", body, re.M):
            gaps.append("%s 缺关键对比表及数据行。" % oid)
    if any(x["figures"] for x in related) and not r["figures"] and "无对应图" not in r["text"]:
        gaps.append("%s 缺「关键证据图」，若确实无对应图请说明原因。" % oid)
    if any(not f["caption"] for f in r["figures"]):
        gaps.append("%s 关键证据图需写看图重点。" % oid)
    return gaps


def observation_states(d, reply_text=None):
    """Independent queues. Promotions have candidate evidence, not a second check round."""
    obs = parse_observations(read_text(d / "observations.md"))
    review = read_text(d / "check.md")
    checks = parse_check(review)
    replies = parse_reply(read_text(d / "reply.md") if reply_text is None else reply_text)
    results = parse_results(read_text(d / "results.md"))
    states = {}
    for item in obs["items"]:
        oid = item["id"]
        if "回收站" in item["title"]:
            continue
        single = {"items": [item]}
        gaps = lint_check(single, checks)
        if gaps:
            states[oid] = {"code": "check", "gaps": gaps}
        else:
            gaps = lint_reply(single, checks, replies)
            if not gaps:
                gaps = final_gaps(oid, replies["items"][oid], results, item["exps"])
            states[oid] = {"code": "reply" if gaps else "curate", "gaps": gaps}
    original = {o["id"] for o in obs["items"]}
    for oid, r in replies["items"].items():
        if oid in original or "回收站" in r["title"]:
            continue
        gaps = final_gaps(oid, r, results, [])
        if not (r["kind"] and r["reply"] and r["now"] and r["exps"]):
            gaps.append("%s 升格发现需写判断、回应、现在的说法和涉及实验。" % oid)
        states[oid] = {"code": "reply" if gaps else "curate", "gaps": gaps}
    decided = decision_rows(replies["missed"])
    for mid in candidate_ids(review):
        if mid not in decided:
            states[mid] = {"code": "reply", "gaps": ["%s 补漏候选缺取舍和理由。" % mid]}
        else:
            decision = decided[mid].strip().strip("|").split("|")[1]
            targets = re.findall(r"O\d+", decision)
            if "不采纳" not in decision and (not targets or any(t not in replies["items"] for t in targets)):
                states[mid] = {"code": "reply", "gaps": ["%s 的取舍需写明实际升格或并入的 O 编号。" % mid]}
    return states


def stages(p: P, rid: str, records=None) -> List[Dict[str, Any]]:
    d = p.round_dir(rid)
    rid = d.name
    has = lambda n: (d / n).is_file()
    todo = []

    def add(who, code, label, say="", deep=False, ids=()):
        todo.append({"who": who, "code": code, "label": label, "say": say, "deep": deep, "ids": list(ids)})

    if not has("plan.md"):
        choice = read_json(d / "choice.json") or {}
        if has("directions.md") and not choice:
            add("you", "pick", "Gemini 给了几个方向，等你选一个")
        else:
            lead = read_md(d / "ask.md")[0].get("from", "")
            dig = "（我点名沿 %s 深挖）" % lead if lead else ""
            if choice:
                dig += "（我选了 %s）" % choice.get("pick")
            add("gemini", "plan", "按你的原话出方案" + dig, "按 lab-plan 技能，给 %s 出方案%s" % (rid, dig), True)
        return todo

    plan = parse_plan(read_text(d / "plan.md"))
    review = parse_review(read_text(d / "review.md")) if has("review.md") else None
    binned = trashed_exps(p, rid)
    ids = [c["id"] for c in plan["cards"] if c["id"] not in binned]
    items = decisions(p, rid)
    ok = approved(p, rid)
    results = parse_results(read_text(d / "results.md"))
    from .runs import list_runs
    latest = {r["exp"]: r for r in (list_runs(p, rid) if records is None else records) if r.get("exp")}
    running = [e for e in ok if latest.get(e, {}).get("status") == "running"]
    stopped = [e for e in ok if e not in running and results.get(e, {}).get("state", "").startswith("停下问你")]
    questions = [e for e in stopped if not answered(p, rid, e, results[e]["question"])]
    answers = load_answers(p, rid)
    processed = [e for e in stopped if e not in questions
                 and latest.get(e, {}).get("decision") == answers[e][-1]]
    resumed = [e for e in stopped if e not in questions and e not in processed]
    active = [e for e in ok if e not in running and e not in stopped and not results.get(e, {}).get("final")]
    record = [e for e in active if e in latest] + processed
    waiting = [e for e in active if e not in latest] + resumed
    join = "、".join
    if waiting:
        say = "按 lab-run 技能处理 %s 的 %s，逐项核对批准和运行状态" % (rid, join(waiting))
        if resumed:
            say += "（我在看板上回答了 %s，见 answers.json）" % join(resumed)
        add("codex", "run", "可执行 " + join(waiting), say, ids=waiting)
    if questions:
        add("you", "answer", join(questions) + " 等你回答，其他项可继续", ids=questions)
    if record:
        add("codex", "record", join(record) + " 已结束，核对输出并记录结果",
            "按 lab-run 核对 %s %s 已有输出，先别重复启动" % (rid, join(record)), ids=record)
    if running:
        add("running", "running", "运行中 " + join(running), ids=running)

    confused = [e for e in ids if items.get(e, {}).get("state") == "confused" and not items[e]["changed"]
                and items[e].get("explanation", _qhash("")) == explanation(d, e)]
    if confused:
        add("gemini", "explain", "等讲解 " + join(confused),
            "按 lab-plan 技能讲解 %s 的 %s，我没看懂" % (rid, join(confused)), ids=confused)
    gaps = response_gaps(plan, review)
    reviewing = plan["version"] < 2 and (review is None or needs_response(review))
    if has("plan.md") and not plan["cards"]:
        add("gemini", "plan", "方案还没有实验卡", "按 lab-plan 补齐 %s 的实验卡" % rid, True)
    elif reviewing and review is None:
        add("codex", "review", "核实方案里的事实", "按 lab-review 技能审 %s 的方案" % rid)
    elif reviewing or gaps:
        missing = join(g["id"] for g in gaps)
        label = ("补齐终版回应 " + missing + "，不另起一轮") if gaps else "逐条回应审稿，出第二版"
        add("gemini", "respond", label, "按 lab-plan 技能处理 %s，%s" % (rid, label), True)
    blocked = {e for g in gaps for e in g["cards"]}
    undecided = [e for e in ids if e not in confused and e not in blocked and
                 (e not in items or items[e]["changed"] or items[e]["state"] == "confused")]
    if undecided and not reviewing:
        add("you", "approve", "可以逐项决定 " + join(undecided), ids=undecided)

    fresh = unseen(ready_results(p, rid), parse_observations(read_text(d / "observations.md")))
    if fresh:
        add("gemini", "observe", "有结果还没看 " + join(fresh),
            "请在新对话按 lab-results 技能独立看 %s 的 %s。先运行 ./bin/lab show %s facts，保留以往观察。" %
            (rid, join(fresh), rid), ids=fresh)
    states = observation_states(d)
    from . import lines
    picked = lines.curated_ids(p, rid)
    for code, who, label, skill in (("check", "codex", "核对", "lab-check"), ("reply", "gemini", "回应核对", "lab-results"),
                                   ("curate", "you", "挑线索", "")):
        group = [o for o, st in states.items() if st["code"] == code and (code != "curate" or o not in picked)]
        if group:
            add(who, code, label + " " + join(group),
                "按 %s 技能%s %s 的 %s，保留其他条目" % (skill, label, rid, join(group)) if skill else "", ids=group)
    if not todo:
        held = [e for e in ids if items.get(e, {}).get("state") == "hold"]
        add("done", "done" if ok else "idle", "暂缓 " + join(held) if held else "目前没有待办")
    return todo


def stage(p: P, rid: str) -> Dict[str, Any]:
    return stages(p, rid)[0]


def round_summary(p: P, rid: str) -> Dict[str, Any]:
    d = p.round_dir(rid)
    ask_meta, ask_body = read_md(d / "ask.md")
    words = re.sub(r"^#.*$", "", ask_body, flags=re.M).strip()
    plan = parse_plan(read_text(d / "plan.md")) if (d / "plan.md").is_file() else None
    actions = stages(p, rid)
    return {"actions": actions, "id": rid, "words": words, "at": ask_meta.get("at", ""),
            "title": (plan["title"] if plan else "") or short(words, 40), "stage": actions[0]}
