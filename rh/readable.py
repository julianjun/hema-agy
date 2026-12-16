"""Plain-language experiment cards and the three design lanes of a round.

A researcher can only judge a plan they can read. Every experiment in a new round carries a
one-sentence summary, the reason it exists, a few plain steps and what would count as a surprise.
English words and abbreviations that reach the card need a glossary entry. Older plans without
these fields still load unchanged.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List

from .util import RHError

LANES = {
    "human": "研究员点名的想法",
    "gradient": "顺着往轮结果",
    "bold": "没有往轮证据撑腰的大胆尝试",
}
REQUIRED = ("plain", "why", "steps", "look_for", "lane")
OPTIONAL = ("cost", "from_advisor", "changes")
LIMITS = {"plain": 90, "why": 260, "look_for": 260, "cost": 60, "changes": 300}
STEP_LIMIT = 120
GLOSSARY_LIMIT = 40
COMMON = {"ai", "gpu", "cpu", "ok", "id", "gb", "mb", "min", "ms", "px"}
WORD = re.compile(r"(?<![A-Za-z0-9])[A-Za-z][A-Za-z0-9]*(?:[-/][A-Za-z0-9]+)*")
NOT_JARGON = re.compile(r"(?:EXP|OBS|PAIN|LOOK)-\d+|[TQHIDFC]\d{3,}|[DE]\d{1,2}|C\d{3,}#[DE]\d{1,2}")
ADVISOR_REF = re.compile(r"(C\d{3,})#([DE]\d{1,2})")


def _text(row: Dict[str, Any], key: str, limit: int) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RHError("每项实验都要写 %s（%s）" % (key, FIELD_LABELS[key]))
    value = " ".join(value.split())
    if len(value) > limit:
        raise RHError("%s 太长（%d 字，上限 %d）：用研究员能一眼看懂的短句" % (FIELD_LABELS[key], len(value), limit))
    return value


FIELD_LABELS = {
    "plain": "一句大白话：这个实验做什么",
    "why": "为什么做：动机、出处或研究员原话",
    "steps": "大概怎么做：2–5 步大白话",
    "look_for": "看什么：什么结果说明什么，什么算意外",
    "lane": "来自哪一路：human / gradient / bold",
    "cost": "大约花多少时间和算力",
    "from_advisor": "来自执笔方哪一条建议，如 C001#E2",
    "changes": "对顾问原建议改了什么、为什么，原样采用写“原样采用”",
}


def clean_run(item: Dict[str, Any], strict: bool) -> Dict[str, Any]:
    """Validate the readable fields of one run. strict=True for a new submission."""
    out: Dict[str, Any] = {}
    present = [k for k in REQUIRED + OPTIONAL if k in item]
    if strict:
        missing = [k for k in REQUIRED if k not in item]
        if missing:
            raise RHError("实验「%s」缺少研究员能读懂的说明：%s。格式见 research-copilot/references/dispatch.md" %
                          (item.get("title", "?"), "、".join(FIELD_LABELS[k] for k in missing)))
    for key in present:
        if key == "steps":
            steps = item["steps"]
            if not isinstance(steps, list) or not 2 <= len(steps) <= 5:
                raise RHError("steps 写 2–5 步大白话，每步一句")
            out["steps"] = []
            for step in steps:
                if not isinstance(step, str) or not step.strip():
                    raise RHError("steps 每一步都要是非空的一句话")
                step = " ".join(step.split())
                if len(step) > STEP_LIMIT:
                    raise RHError("步骤太长（%d 字，上限 %d）：拆开或删掉参数细节" % (len(step), STEP_LIMIT))
                out["steps"].append(step)
        elif key == "lane":
            if item["lane"] not in LANES:
                raise RHError("lane 只能是 human（你点名的）、gradient（顺着往轮结果）或 bold（大胆尝试）")
            out["lane"] = item["lane"]
        elif key == "from_advisor":
            ref = item["from_advisor"]
            if not isinstance(ref, str) or not ADVISOR_REF.fullmatch(ref.strip()):
                raise RHError("from_advisor 写执笔方回复里的编号，如 C001#E2")
            out["from_advisor"] = ref.strip()
        else:
            out[key] = _text(item, key, LIMITS[key])
    if "from_advisor" in out and "changes" not in out:
        raise RHError("来自执笔方建议的实验要写 changes：原样采用，或改了什么、为什么。不要悄悄改动")
    if out.get("lane") == "gradient" and not item.get("depends_on"):
        raise RHError("gradient 一路要在 depends_on 写出它顺着的往轮实验编号")
    return out


def glossary(data: Any) -> Dict[str, str]:
    if data is None:
        return {}
    if not isinstance(data, dict) or len(data) > GLOSSARY_LIMIT:
        raise RHError("glossary 写成 {术语: 大白话解释}，最多 %d 条" % GLOSSARY_LIMIT)
    out = {}
    for term, meaning in data.items():
        if (not isinstance(term, str) or not term.strip() or len(term) > 40
                or not isinstance(meaning, str) or not meaning.strip() or len(meaning) > 160):
            raise RHError("术语解释写成 {\"术语\": \"一句不超过 160 字的大白话\"}")
        out[" ".join(term.split())] = " ".join(meaning.split())
    return out


def jargon(texts: Iterable[str]) -> List[str]:
    found: Dict[str, str] = {}
    for text in texts:
        for word in WORD.findall(NOT_JARGON.sub(" ", text or "")):
            if len(word) >= 2 and word.lower() not in COMMON:
                found.setdefault(word.lower(), word)
    return list(found.values())


def uncovered(texts: Iterable[str], terms: Dict[str, str]) -> List[str]:
    covered = set()
    for term in terms:
        covered.update(w.lower() for w in WORD.findall(term))
        covered.add(term.lower())
    return [w for w in jargon(texts) if w.lower() not in covered]


def card_texts(run: Dict[str, Any]) -> List[str]:
    return [run.get("title", ""), run.get("plain", ""), run.get("why", ""), run.get("look_for", "")] + list(run.get("steps") or [])


def require_cards(spec: Dict[str, Any], terms: Dict[str, str], *, has_history: bool) -> None:
    """A new round must be readable and must not put every item on the latest result."""
    runs = [r for b in spec.get("branches", []) for r in b.get("runs", [])]
    if not runs:
        return
    for run in runs:
        missing = uncovered(card_texts(run), terms)
        if missing:
            raise RHError("实验「%s」里有没解释的术语：%s。在取证 JSON 顶层 glossary 用一句大白话解释，"
                          "或改写成中文" % (run["title"], "、".join(missing[:8])))
    lanes = [r["lane"] for r in runs]
    if not has_history and "gradient" in lanes:
        raise RHError("首轮没有往轮结果可顺着，gradient 改为 human 或 bold")
    if len(runs) >= 3 and set(lanes) == {"gradient"}:
        raise RHError("本轮每项都顺着上轮结果。至少留一项研究员点名的（human）或不靠往轮证据的大胆尝试（bold），"
                      "眼光不要只停在上一轮")


def lanes(data: Any, strict: bool) -> Dict[str, str]:
    """selection.lanes: what each lane proposed and kept, or why it has nothing this round."""
    if data is None and not strict:
        return {}
    if not isinstance(data, dict) or set(data) != set(LANES):
        raise RHError("selection.lanes 要分别交代 human、gradient、bold 三路：各提了什么、留下哪些，"
                      "或这一路为什么没有（例如“研究员这轮没提具体想法”“首轮还没有往轮结果”）")
    out = {}
    for key in LANES:
        value = data[key]
        if not isinstance(value, str) or not value.strip() or len(value) > 400:
            raise RHError("selection.lanes.%s 写一到两句话（不超过 400 字）" % key)
        out[key] = " ".join(value.split())
    return out
