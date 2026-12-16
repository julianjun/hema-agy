"""Online literature lookups with free APIs (arXiv, OpenAlex, Semantic Scholar).

Three uses:
  lab lit search "query"        quick cross-source search (Codex's search job uses it next to web search)
  lab lit verify "exact title"  does this paper exist, where and when?  (anti-hallucination check)
  lab lit local "keywords"      what have we already searched and read?  (earlier search.md files, offline)

Optional env: S2_API_KEY, OPENALEX_API_KEY.  Nothing personal is sent.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

ATOM = "{http://www.w3.org/2005/Atom}"
UA = "lab-research-tool/1.0 (literature lookup)"


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKC", t or "").lower()
    return re.sub(r"[^a-z0-9一-鿿]+", "", t)


def _get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 25) -> Optional[str]:
    req = urllib.request.Request(url, headers=dict({"User-Agent": UA}, **(headers or {})))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, OSError, ValueError):
        return None


def arxiv(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    terms = " AND ".join("all:%s" % w for w in re.findall(r"[\w\-]+", query)[:12])
    body = _get("https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": terms or query, "start": 0, "max_results": limit}))
    if not body:
        return []
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    out = []
    for e in root.findall(ATOM + "entry"):
        title = re.sub(r"\s+", " ", (e.findtext(ATOM + "title") or "")).strip()
        year = (e.findtext(ATOM + "published") or "")[:4]
        out.append({"title": title, "year": int(year) if year.isdigit() else None, "venue": "arXiv",
                    "url": (e.findtext(ATOM + "id") or "").strip(), "source": "arxiv",
                    "abstract": re.sub(r"\s+", " ", e.findtext(ATOM + "summary") or "").strip()})
    return out


def openalex(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    params: Dict[str, Any] = {"search": query, "per_page": min(limit, 50)}
    if os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = os.environ["OPENALEX_API_KEY"]
    body = _get("https://api.openalex.org/works?" + urllib.parse.urlencode(params))
    try:
        data = json.loads(body or "")
    except ValueError:
        return []
    out = []
    for w in data.get("results", []):
        src = ((w.get("primary_location") or {}).get("source") or {})
        out.append({"title": w.get("title") or "", "year": w.get("publication_year"),
                    "venue": src.get("display_name") or "", "url": w.get("doi") or w.get("id"),
                    "source": "openalex", "citations": w.get("cited_by_count")})
    return out


def s2(query: str, limit: int = 10) -> List[Dict[str, Any]]:
    headers = {"x-api-key": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}
    body = _get("https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(
        {"query": query, "limit": min(limit, 50), "fields": "title,year,venue,externalIds,url,citationCount"}), headers)
    try:
        data = json.loads(body or "")
    except ValueError:
        return []
    return [{"title": p.get("title") or "", "year": p.get("year"), "venue": p.get("venue") or "",
             "url": p.get("url"), "source": "s2", "citations": p.get("citationCount")}
            for p in data.get("data", []) or []]


SOURCES = {"arxiv": arxiv, "openalex": openalex, "s2": s2}


def search(query: str, limit: int = 10, sources: Optional[List[str]] = None) -> Dict[str, Any]:
    merged: Dict[str, Dict[str, Any]] = {}
    status = {}
    for name in sources or list(SOURCES):
        res = SOURCES[name](query, limit)
        status[name] = len(res)
        for p in res:
            key = norm(p["title"])[:100]
            if not key:
                continue
            if key in merged:
                merged[key]["source"] += "," + p["source"]
                for k in ("venue", "year", "citations"):
                    if not merged[key].get(k) and p.get(k):
                        merged[key][k] = p[k]
            else:
                merged[key] = dict(p)
    return {"papers": list(merged.values()), "per_source": status}


def verify(title: str) -> Dict[str, Any]:
    """Look a title up everywhere; report the closest match and how close it is."""
    res = search(title, limit=5)
    target = norm(title)
    best, best_ratio = None, 0.0
    for p in res["papers"]:
        r = difflib.SequenceMatcher(None, target, norm(p["title"])).ratio()
        if r > best_ratio:
            best, best_ratio = p, r
    reachable = any(v for v in res["per_source"].values())
    if best_ratio >= 0.93:
        verdict = "找到了"
    elif best_ratio >= 0.75:
        verdict = "有相近的题目，请核对是不是同一篇"
    elif not reachable:
        verdict = "检索服务都没响应，无法判断（不等于不存在）"
    else:
        verdict = "没找到：可能记错了题目，或者这篇不存在"
    return {"title": title, "verdict": verdict, "match": best, "similarity": round(best_ratio, 2),
            "per_source": res["per_source"]}


def local(p: Any, query: str, limit: int = 20) -> List[Dict[str, Any]]:
    """Lines of earlier search results (rounds not in the bin, idea collision checks) that match the query.

    The cheapest literature source of all: papers someone here already found and summarised."""
    words = [w.lower() for w in re.findall(r"[\w\-]+", query or "") if len(w) > 1]
    if not words:
        return []
    need = max(1, -(-len(words) * 3 // 5))  # at least 60 % of the words
    files = sorted(p.rounds.glob("R*/search.md")) + sorted(p.ideas.glob("*.search.md"))
    hits = []
    for f in files:
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for i, line in enumerate(lines, 1):
            low = line.lower()
            n = sum(w in low for w in words)
            if n >= need and line.strip():
                hits.append({"file": str(f.relative_to(p.root)), "line": i, "text": line.strip(), "score": n})
    hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
    return hits[:limit]
