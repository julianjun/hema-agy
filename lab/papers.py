"""Offline search over ~124k top-venue paper titles (abstracts for ~18k), 2021–2026.

papers/top-venues-*.jsonl.gz rows: [venue, year, tier, title, abstract, url, domains]
tier: accepted | oral | spotlight | highlight | award

Cheap first pass for both assistants: who already did something close, and which
other fields studied the same abstract problem.  Titles come from official lists;
abstracts are partial.  It is a map, not evidence.
"""
from __future__ import annotations

import gzip
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .core import TOOL_ROOT

TIER_RANK = {"award": 4, "oral": 3, "spotlight": 2, "highlight": 2, "accepted": 0}
STOP = set("a an the of for and or in on with to via by from as at is are be we our using based towards toward "
           "into under over through without".split())


def _files(root: Optional[Path] = None) -> List[Path]:
    base = (root or TOOL_ROOT) / "papers"
    return sorted(base.glob("top-venues-*.jsonl.gz"))


def rows(root: Optional[Path] = None) -> Iterable[List[Any]]:
    for f in _files(root):
        with gzip.open(f, "rt", encoding="utf-8") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def tokens(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", (text or "").lower()) if t not in STOP and len(t) > 1]


def search(query: str, top: int = 15, venue: str = "", year_from: int = 0, tier: str = "",
           root: Optional[Path] = None) -> List[Dict[str, Any]]:
    q = tokens(query)
    if not q:
        return []
    phrases = [ph.lower() for ph in re.findall(r'"([^"]+)"', query)]
    venues = {v.strip().upper() for v in venue.split(",") if v.strip()}
    tiers = {t.strip().lower() for t in tier.split(",") if t.strip()}
    # document frequency over titles for idf (one pass, cheap enough: ~124k rows)
    docs = []
    df: Dict[str, int] = {}
    for r in rows(root):
        v, y, t, title, abstract = r[0], r[1], r[2], r[3], r[4]
        if venues and str(v).upper() not in venues:
            continue
        if year_from and int(y or 0) < year_from:
            continue
        if tiers and str(t).lower() not in tiers and not ("top" in tiers and TIER_RANK.get(t, 0) >= 2):
            continue
        tt = set(tokens(title))
        at = set(tokens(abstract)) if abstract else set()
        for w in set(q):
            if w in tt or w in at:
                df[w] = df.get(w, 0) + 1
        if any(w in tt or w in at for w in q):
            docs.append((r, tt, at))
    n = max(len(docs), 1)
    out = []
    for r, tt, at in docs:
        score = 0.0
        for w in set(q):
            idf = math.log(1 + n / (1 + df.get(w, 0)))
            if w in tt:
                score += 2.0 * idf
            elif w in at:
                score += 0.7 * idf
        text = (r[3] + " " + (r[4] or "")).lower()
        for ph in phrases:
            if ph in text:
                score += 3.0
        score += 0.15 * TIER_RANK.get(r[2], 0)
        out.append((score, r))
    out.sort(key=lambda x: (-x[0], -(x[1][1] or 0)))
    res = []
    for score, r in out[:top]:
        res.append({"venue": r[0], "year": r[1], "tier": r[2], "title": r[3], "abstract": r[4] or "",
                    "url": r[5], "domains": r[6], "score": round(score, 2)})
    return res


def stats(root: Optional[Path] = None) -> Dict[str, Any]:
    n = 0
    with_abs = 0
    by_venue: Dict[str, int] = {}
    for r in rows(root):
        n += 1
        with_abs += 1 if r[4] else 0
        by_venue[r[0]] = by_venue.get(r[0], 0) + 1
    return {"papers": n, "with_abstract": with_abs, "by_venue": by_venue}
