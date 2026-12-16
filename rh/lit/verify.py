"""Citation existence verification (anti-hallucination), after ARIS verify_papers semantics.

status:
  verified        an authoritative source returned the paper (arXiv id, DOI, or title match ≥ threshold)
  unverified      every layer answered definitively and nothing matched (likely hallucinated)
  verify_pending  a layer was refused / rate-limited / unreachable before a match — never counted as fake
"""
from __future__ import annotations

import difflib
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..config import CACHE_DIR
from . import http
from . import sources as S

TITLE_MATCH = 0.90
CACHE_TTL = 30 * 86400


def _ratio(a: Optional[str], b: Optional[str]) -> float:
    na, nb = S.norm_title(a), S.norm_title(b)
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def _cache_path() -> Path:
    return CACHE_DIR / "verify_cache.json"


def _cache_load() -> Dict[str, Any]:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    now = time.time()
    return {k: v for k, v in data.items() if now - v.get("_t", 0) < CACHE_TTL}


def _cache_save(cache: Dict[str, Any]) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _cache_path().write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def _by_arxiv(aid: str) -> Dict[str, Any]:
    code, body = http.get("https://export.arxiv.org/api/query?" + http.qs({"id_list": aid, "max_results": 1}),
                          expect="xml", retries=2)
    if code == 200 and body:
        try:
            ps = S.parse_arxiv(body)
        except Exception:
            return {"status": "verify_pending", "reason": "arxiv_parse_error"}
        if ps:
            return {"status": "verified", "method": "arxiv", "matched": ps[0]}
        return {"status": "unverified", "reason": "arxiv_id_not_found"}
    return {"status": "verify_pending", "reason": "arxiv_http_%s" % code}


def _by_doi(doi: str) -> Dict[str, Any]:
    pending = None
    code, body = http.get("https://api.crossref.org/works/" + doi, retries=1)
    if code == 200 and body:
        ps = S.parse_crossref(body)
        if ps:
            return {"status": "verified", "method": "crossref", "matched": ps[0]}
    elif code != 404:
        pending = "crossref_http_%s" % code
    # DataCite DOIs (e.g. arXiv 10.48550/...) are 404 at CrossRef: ask OpenAlex too
    code2, body2 = http.get("https://api.openalex.org/works/doi:" + doi, retries=1)
    if code2 == 200 and body2:
        ps = S.parse_openalex(body2)
        if ps:
            return {"status": "verified", "method": "openalex-doi", "matched": ps[0]}
    elif code2 != 404:
        pending = pending or "openalex_http_%s" % code2
    if pending:
        return {"status": "verify_pending", "reason": pending}
    return {"status": "unverified", "reason": "doi_not_found"}


def _by_title(title: str, year: Optional[int]) -> Dict[str, Any]:
    pending = None
    definitive = 0
    best: Optional[Dict[str, Any]] = None
    best_r = 0.0
    for source in ("openalex", "s2", "arxiv"):
        res = S.search(source, title, limit=5)
        if res["status"] not in ("ok", "empty"):
            pending = pending or "%s_%s" % (source, res["status"])
            continue
        definitive += 1
        for p in res["papers"]:
            r = _ratio(title, p.get("title"))
            if r > best_r:
                best, best_r = p, r
        if best_r >= TITLE_MATCH:
            out = {"status": "verified", "method": "%s-title" % source, "matched": best, "similarity": round(best_r, 3)}
            if year and best and best.get("year") and abs(int(best["year"]) - int(year)) > 1:
                out["warnings"] = ["year_mismatch: claimed %s, found %s" % (year, best["year"])]
            return out
    # two independent indexes answering "nothing close" is a definitive miss even if a third was down
    if pending and not (definitive >= 2 and best_r < 0.75):
        return {"status": "verify_pending", "reason": pending,
                "closest": best.get("title") if best else None, "similarity": round(best_r, 3)}
    return {"status": "unverified", "reason": "no_title_match", "closest": best.get("title") if best else None,
            "similarity": round(best_r, 3)}


def _resolve(p: Dict[str, Any]) -> Dict[str, Any]:
    tried: List[Dict[str, Any]] = []
    # A published DOI supplies the venue for the published version. An
    # identifier for a different title never vouches for the supplied paper.
    for field, lookup in (("doi", _by_doi), ("arxiv_id", _by_arxiv)):
        if not p.get(field):
            continue
        r = lookup(p[field])
        if r["status"] == "verified":
            if not p.get("title") or _ratio(p["title"], r["matched"].get("title")) >= TITLE_MATCH:
                return r
            r = {"status": "unverified", "reason": field + "_title_mismatch",
                 "closest": r["matched"].get("title")}
        tried.append(r)
    if p.get("title"):
        r = _by_title(p["title"], p.get("year"))
        if r["status"] == "verified":
            return r
        tried.append(r)
    if not tried:
        return {"status": "unverified", "reason": "no_identifier_or_title"}
    for r in tried:  # an id that resolves to a different paper is strong evidence of fabrication
        if r.get("reason") in ("doi_title_mismatch", "arxiv_id_title_mismatch"):
            return r
    for r in tried:
        if r["status"] == "verify_pending":
            return r
    return tried[-1]


def verify_one(paper: Dict[str, Any], use_cache: bool = True, cache: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    p = dict(paper)
    p["doi"] = S.norm_doi(p.get("doi"))
    p["arxiv_id"] = S.norm_arxiv(p.get("arxiv_id"))
    key = S.paper_key(p)
    if use_cache and cache is not None and key in cache:
        out = dict(cache[key])
        out.pop("_t", None)
        out["cached"] = True
    else:
        out = _resolve(p)
        if cache is not None and out["status"] != "verify_pending":
            cache[key] = dict(out, _t=time.time())
        out = dict(out)
    claimed = str(p.get("venue") or "")
    m = out.get("matched") or {}
    if out["status"] == "verified" and claimed and m:
        from .venues import top_venue

        ct, mt = top_venue(claimed), top_venue(m.get("venue"))
        if ct and ct != mt:
            out["warnings"] = list(out.get("warnings") or []) + [
                "venue_unconfirmed: claimed %s, source says %s" % (claimed, m.get("venue"))]
    return out


def verify_many(papers: List[Dict[str, Any]], use_cache: bool = True) -> Dict[str, Any]:
    cache = _cache_load() if use_cache else {}
    rows = []
    for i, p in enumerate(papers):
        r = verify_one(p, use_cache=use_cache, cache=cache)
        rows.append(dict(r, input=p, id=p.get("id") or i + 1))
    if use_cache:
        _cache_save(cache)
    n = len(rows) or 1
    unv = sum(1 for r in rows if r["status"] == "unverified")
    pend = sum(1 for r in rows if r["status"] == "verify_pending")
    warn = sum(1 for r in rows if r.get("warnings"))
    rate = unv / n
    verdict = "PASS"
    if unv or pend or warn:
        verdict = "WARN"
    if rate >= 0.2:
        verdict = "BLOCKED"
    return {"verdict": verdict, "total": len(rows), "verified": sum(1 for r in rows if r["status"] == "verified"),
            "unverified": unv, "verify_pending": pend, "hallucination_rate": round(rate, 3), "papers": rows}
