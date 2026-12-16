"""Rounds: the human's words → plan → review → approval → results → observations → check.

A round lives in research/rounds/R003/ as plain Markdown files written by the
assistants, plus a few JSON files written only by `lab` itself:

  ask.md            the researcher's words, verbatim (lab new)
  directions.md     Gemini: 2–4 directions when the ask is vague (optional)
  choice.json       which direction the researcher picked (dashboard / lab pick)
  search_brief.md   Gemini: what Codex should look for (optional)
  search.md         Codex: literature + practice search (optional)
  plan.md           Gemini: experiment cards (version 1, then at most version 2)
  plan.v1.md        snapshot of the version Codex reviewed (lab ask codex review)
  review.md         Codex: review of version 1
  approval.json     the researcher's decision per experiment (human only)
  explain.md        Gemini: plain explanations for cards marked "没看懂"
  results.md        Codex: facts only, per approved experiment
  observations.md   Gemini: surprises and leads, written before seeing any critique
  check.md          Codex: numbers/bug check of each observation (annotates, never deletes)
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
    total = 0.0
    known = True
    for c in plan["cards"]:
        h = hours_in(c["fields"].get("代价", ""))
        if h is None:
            known = False
        else:
            total += h
    return {"cards": per_card, "warnings": warnings, "hours": round(total, 1) if plan["cards"] else 0.0,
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
            "plan_version": _int(meta.get("plan_version"), 1), "body": body}


def lint_review(p: P, text: str) -> List[str]:
    cfg = load_config(p)
    r = parse_review(text)
    probs = []
    if not r["strengths"].strip():
        probs.append("先写「值得做的地方」：这个方案好在哪里。")
    blocking = [o for o in r["objections"] if o["blocking"]]
    limit = int(cfg["rounds"]["max_blocking_objections"])
    if len(blocking) > limit:
        probs.append("会拦住方案的意见最多 %d 条（现在 %d 条）：只留最要紧的，其余改成【建议】。" % (limit, len(blocking)))
    for o in r["objections"]:
        if o["type"] not in BLOCKING_TYPES + SOFT_TYPES:
            probs.append("%s 的类型「%s」不在允许范围：%s。" % (o["id"], o["type"], " / ".join(BLOCKING_TYPES + SOFT_TYPES)))
        if o["blocking"] and not re.search(r"依据", o["text"]):
            probs.append("%s 会拦住方案，必须写「依据」（文件、命令输出、链接或论文）。" % o["id"])
        if o["type"] == "同行常做" and not re.search(r"https?://|arxiv|doi|\d{4}", o["text"], re.I):
            probs.append("%s 说同行常做，要举出一篇同行论文。" % o["id"])
    return probs


# ── results, observations, checks ───────────────────────────────────────────

FINAL_STATES = ("完成", "部分完成", "没跑", "停下问你", "放弃")


def parse_results(text: str) -> Dict[str, Dict[str, Any]]:
    _, body = _front(text)
    out = {}
    for eid, title, sec in sections(body, r"E\d+"):
        f = fields(sec)
        state = ""
        for k, v in f.items():
            if k.startswith("状态"):
                state = v.split("。")[0].strip()
        question = next((v for k, v in f.items() if k.startswith("问你")), "")
        out[eid] = {"title": title, "state": state, "question": question, "fields": f, "text": sec,
                    "final": any(state.startswith(s) for s in FINAL_STATES)}
    return out


def parse_observations(text: str) -> Dict[str, Any]:
    meta, body = _front(text)
    obs = []
    for oid, title, sec in sections(body, r"O\d+"):
        f = fields(sec)
        exps = sorted(set(re.findall(r"\bE\d+\b", next((v for k, v in f.items() if k.startswith("涉及")), "") or sec)))
        sure = next((v for k, v in f.items() if k.startswith("把握")), "")
        obs.append({"id": oid, "title": title, "fields": f, "text": sec, "exps": exps, "sure": sure})
    return {"meta": meta, "items": obs, "nothing": named_section(body, r"没发现|这轮没有"), "body": body}


def parse_check(text: str) -> Dict[str, Dict[str, Any]]:
    _, body = _front(text)
    out = {}
    for oid, title, sec in sections(body, r"O\d+"):
        f = fields(sec)
        nums = next((v for k, v in f.items() if k.startswith("数字")), "")
        bug = next((v for k, v in f.items() if k.startswith("可能是") or "bug" in k.lower()), "")
        claim = next((v for k, v in f.items() if k.startswith("说法")), "")
        mark = "✗" if "✗" in nums else ("✓" if "✓" in nums else "?")
        out[oid] = {"numbers": nums, "bug": bug, "claim": claim, "mark": mark, "text": sec}
    return out


# ── approvals (human only) ─────────────────────────────────────────────────

APPROVAL_STATES = {"approved": "批准", "hold": "暂缓", "confused": "没看懂", "dropped": "不做"}


def load_approval(p: P, rid: str) -> Dict[str, Any]:
    d = p.round_dir(rid, include_trash=True)
    return read_json(d / "approval.json", {}) or {"items": {}, "history": []}


def decide(p: P, rid: str, decisions: Dict[str, Tuple[str, str]], via: str) -> Dict[str, Any]:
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
        if state == "approved" and lint["cards"].get(eid):
            raise LabError("%s 还不能批准：%s。请让 Gemini 补全卡片。" % (eid, "；".join(lint["cards"][eid])))
        card = next(c for c in plan["cards"] if c["id"] == eid)
        ap["items"][eid] = {"state": state, "note": note or "", "at": now(), "via": via,
                            "plan_version": plan["version"], "card": card_hash(card)}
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
    for name, pattern in (("results.md", r"E\d+"), ("observations.md", r"O\d+"), ("check.md", r"O\d+")):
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
        if name == "check.md":
            obs_ids = set(trashed_exps(p, rid).get(eid, {}).get("observations", []))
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


def new_round(p: P, words: str, who: str = "研究员") -> str:
    if not words.strip():
        raise LabError("把你的原话写进来：lab new \"我想看看……\"")
    rid = next_round_id(p)
    d = p.rounds / rid
    d.mkdir(parents=True)
    atomic_write(d / "ask.md", "---\nround: %s\nat: %s\nby: %s\n---\n# %s · 你的原话\n\n%s\n"
                 % (rid, now(), who, rid, words.strip()))
    return rid


def stage(p: P, rid: str) -> Dict[str, Any]:
    """Who moves next, in plain words, plus the phrase to say to that assistant."""
    d = p.round_dir(rid)
    has = lambda n: (d / n).is_file()  # noqa: E731
    def step(who: str, label: str, say: str = "", code: str = "") -> Dict[str, Any]:
        return {"who": who, "label": label, "say": say, "code": code}

    if has("directions.md") and not has("plan.md"):
        choice = read_json(d / "choice.json")
        if not choice:
            return step("you", "Gemini 给了几个方向，等你选一个（或都不要、说说你的想法）", "", "pick")
        return step("gemini", "按你选的方向 %s 出方案" % choice.get("pick"),
                    "按 lab-plan 技能，给 %s 出方案（我选了 %s）" % (rid, choice.get("pick")), "plan")
    if not has("plan.md"):
        return step("gemini", "Gemini 读你的原话、出方案", "按 lab-plan 技能，给 %s 出方案" % rid, "plan")
    plan = parse_plan(read_text(d / "plan.md"))
    review = parse_review(read_text(d / "review.md")) if has("review.md") else None
    if review is None and plan["version"] < 2:
        return step("codex", "Codex 审方案（查事实、查能不能跑，只拦硬问题）",
                    "按 lab-review 技能审 %s 的方案" % rid, "review")
    if review and plan["version"] < 2 and any(o["blocking"] for o in review["objections"]):
        return step("gemini", "审稿回来了，Gemini 逐条判断并出第二版（最后一版）",
                    "%s 的审稿回来了，按 lab-plan 技能回应并出第二版" % rid, "respond")
    items = decisions(p, rid)
    ids = [c["id"] for c in plan["cards"]]
    undecided = [e for e in ids if e not in items or items[e]["changed"]]
    confused = [e for e in ids if items.get(e, {}).get("state") == "confused" and not items[e]["changed"]]
    if confused and not _newer(d / "explain.md", d / "approval.json"):
        return step("gemini", "你标了没看懂：%s，等 Gemini 用大白话讲" % "、".join(confused),
                    "按 lab-plan 技能讲解 %s 的 %s，我没看懂" % (rid, "、".join(confused)), "explain")
    if undecided and not approved(p, rid):
        return step("you", "方案定稿了，等你逐项批准（可以只批一部分）", "", "approve")
    ok = approved(p, rid)
    results = parse_results(read_text(d / "results.md")) if has("results.md") else {}
    waiting = [e for e in ok if not results.get(e, {}).get("final")]
    questions = [e for e in ok if results.get(e, {}).get("state", "").startswith("停下问你")]
    if questions:
        return step("you", "Codex 有问题要问你（%s），其他已批准的照常跑" % "、".join(questions), "", "answer")
    if waiting:
        return step("codex", "Codex 跑已批准的实验：%s" % "、".join(waiting),
                    "按 lab-run 技能跑 %s 已批准的实验" % rid, "run")
    if not ok:
        if undecided:
            return step("you", "还有实验等你决定：%s" % "、".join(undecided), "", "approve")
        return step("done", "这一轮没有要跑的实验", "", "idle")
    if not has("observations.md"):
        return step("gemini", "结果出来了，Gemini 读结果、找意外", "按 lab-results 技能读 %s 的结果" % rid, "observe")
    obs = parse_observations(read_text(d / "observations.md"))
    if obs["items"] and not has("check.md"):
        return step("codex", "Codex 核对 Gemini 的观察（只查数字和 bug，不删）",
                    "按 lab-check 技能核对 %s 的观察" % rid, "check")
    from . import lines
    picked = lines.curated_ids(p, rid)
    left = [o["id"] for o in obs["items"] if o["id"] not in picked and "回收站" not in o["title"]]
    if left:
        return step("you", "等你挑线索：哪些值得记住（%s）" % "、".join(left), "", "curate")
    if undecided:
        return step("you", "这一轮还有没决定的实验：%s" % "、".join(undecided), "", "approve")
    held = [e for e in ids if items.get(e, {}).get("state") == "hold"]
    if held:
        return step("done", "这一轮结束了（暂缓的 %s 想跑时再批准）" % "、".join(held), "", "done")
    return step("done", "这一轮结束了", "", "done")


def _newer(a: Path, b: Path) -> bool:
    try:
        return a.is_file() and (not b.is_file() or a.stat().st_mtime >= b.stat().st_mtime)
    except OSError:
        return False


def round_summary(p: P, rid: str) -> Dict[str, Any]:
    d = p.round_dir(rid)
    ask_meta, ask_body = read_md(d / "ask.md")
    words = re.sub(r"^#.*$", "", ask_body, flags=re.M).strip()
    plan = parse_plan(read_text(d / "plan.md")) if (d / "plan.md").is_file() else None
    return {"id": rid, "words": words, "at": ask_meta.get("at", ""),
            "title": (plan["title"] if plan else "") or short(words, 40), "stage": stage(p, rid)}
