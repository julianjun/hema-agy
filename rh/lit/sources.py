"""Free literature APIs: arXiv, OpenAlex, Semantic Scholar, DBLP, OpenReview, CrossRef.

Every source returns the same paper dict so results can be merged and deduplicated:
  {title, authors, year, venue, doi, arxiv_id, openreview_id, url, abstract, citations,
   listed_in, comment, sources}
Parsers are pure functions (tested on recorded fixtures); `search()` adds HTTP + status mapping.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from typing import Any, Callable, Dict, List, Optional

from . import http

ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"
SOURCES = ("arxiv", "openalex", "s2", "dblp", "openreview", "crossref")
DEFAULT_SOURCES = ("arxiv", "openalex", "s2", "openreview")


def norm_title(t: Optional[str]) -> str:
    t = unicodedata.normalize("NFKC", t or "").lower()
    return re.sub(r"[^a-z0-9一-鿿]+", "", t)


def norm_doi(d: Optional[str]) -> Optional[str]:
    if not d:
        return None
    d = str(d).strip().lower()
    d = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", d)
    return d or None


def norm_arxiv(a: Optional[str]) -> Optional[str]:
    if not a:
        return None
    a = str(a).strip()
    a = re.sub(r"^(https?://arxiv\.org/(abs|pdf)/|arxiv:)", "", a, flags=re.I)
    a = re.sub(r"\.pdf$", "", a)
    return re.sub(r"v\d+$", "", a) or None


def paper_key(p: Dict[str, Any]) -> str:
    if p.get("doi") and not str(p["doi"]).startswith("10.48550/arxiv"):
        return "doi:" + p["doi"]
    if p.get("arxiv_id"):
        return "arxiv:" + p["arxiv_id"]
    return "title:" + norm_title(p.get("title"))[:120]


def _paper(**kw: Any) -> Dict[str, Any]:
    p = {"title": None, "authors": [], "year": None, "venue": None, "doi": None, "arxiv_id": None,
         "openreview_id": None, "url": None, "abstract": None, "citations": None, "listed_in": [],
         "comment": None, "sources": []}
    p.update({k: v for k, v in kw.items() if v is not None})
    if p.get("title"):
        p["title"] = re.sub(r"\s+", " ", str(p["title"])).strip()
    if p.get("abstract"):
        p["abstract"] = re.sub(r"\s+", " ", str(p["abstract"])).strip()[:1500]
    p["doi"] = norm_doi(p.get("doi"))
    p["arxiv_id"] = norm_arxiv(p.get("arxiv_id"))
    p["authors"] = [a for a in (p.get("authors") or []) if a][:8]
    return p


# ─── parsers ───────────────────────────────────────────────────────────────

def parse_arxiv(xml_text: str) -> List[Dict[str, Any]]:
    root = ET.fromstring(xml_text)
    out = []
    for e in root.findall(ATOM + "entry"):
        aid = (e.findtext(ATOM + "id") or "").strip()
        if "/abs/" not in aid:  # arXiv returns an <entry> describing the error on bad queries
            continue
        year = (e.findtext(ATOM + "published") or "")[:4]
        doi = e.findtext(ARXIV_NS + "doi")
        jref = e.findtext(ARXIV_NS + "journal_ref")
        out.append(_paper(title=e.findtext(ATOM + "title"),
                          authors=[(a.findtext(ATOM + "name") or "").strip() for a in e.findall(ATOM + "author")],
                          year=int(year) if year.isdigit() else None, venue=jref.strip() if jref else "arXiv",
                          doi=doi, arxiv_id=aid.split("/abs/")[-1], url="https://arxiv.org/abs/%s" % norm_arxiv(aid.split("/abs/")[-1]),
                          abstract=e.findtext(ATOM + "summary"), comment=(e.findtext(ARXIV_NS + "comment") or None),
                          sources=["arxiv"]))
    return out


def _openalex_abstract(inv: Optional[Dict[str, List[int]]]) -> Optional[str]:
    if not inv:
        return None
    pos = []
    for word, idxs in inv.items():
        for i in idxs:
            pos.append((i, word))
    return " ".join(w for _, w in sorted(pos))


def parse_openalex(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, str):
        data = json.loads(data)
    items = data.get("results") if isinstance(data, dict) and "results" in data else [data]
    out = []
    for r in items or []:
        if not isinstance(r, dict) or not r.get("title") and not r.get("display_name"):
            continue
        loc = r.get("primary_location") or {}
        src = loc.get("source") or {}
        ids = r.get("ids") or {}
        arx = None
        for l in (r.get("locations") or []) + [loc]:
            u = (l or {}).get("landing_page_url") or ""
            m = re.search(r"arxiv\.org/abs/([\w.\-/]+)", u)
            if m:
                arx = m.group(1)
        venue = src.get("display_name")
        if venue and "arxiv" in venue.lower():
            venue = "arXiv"
        out.append(_paper(title=r.get("title") or r.get("display_name"),
                          authors=[((a.get("author") or {}).get("display_name")) for a in r.get("authorships") or []],
                          year=r.get("publication_year"), venue=venue, doi=r.get("doi") or ids.get("doi"),
                          publication_type=r.get("type"),
                          arxiv_id=arx, url=loc.get("landing_page_url") or r.get("id"),
                          abstract=_openalex_abstract(r.get("abstract_inverted_index")),
                          citations=r.get("cited_by_count"), listed_in=src.get("listed_in") or [],
                          sources=["openalex"]))
    return out


def parse_s2(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, str):
        data = json.loads(data)
    items = data.get("data") if isinstance(data, dict) and "data" in data else [data]
    out = []
    for r in items or []:
        if not isinstance(r, dict) or not r.get("title"):
            continue
        ext = r.get("externalIds") or {}
        pv = r.get("publicationVenue") or {}
        out.append(_paper(title=r.get("title"), authors=[a.get("name") for a in r.get("authors") or []],
                          year=r.get("year"), venue=r.get("venue") or pv.get("name"), doi=ext.get("DOI"),
                          arxiv_id=ext.get("ArXiv"), url=r.get("url"), abstract=r.get("abstract"),
                          citations=r.get("citationCount"), sources=["s2"]))
    return out


def parse_dblp(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, str):
        data = json.loads(data)
    hits = (((data or {}).get("result") or {}).get("hits") or {}).get("hit") or []
    out = []
    for h in hits:
        info = h.get("info") or {}
        auth = (info.get("authors") or {}).get("author") or []
        if isinstance(auth, dict):
            auth = [auth]
        names = [re.sub(r"\s+\d{4}$", "", a.get("text", "") if isinstance(a, dict) else str(a)) for a in auth]
        venue = info.get("venue")
        if isinstance(venue, list):
            venue = " / ".join(venue)
        if venue == "CoRR":
            venue = "arXiv"
        ee = info.get("ee") if isinstance(info.get("ee"), str) else None
        arx = None
        if ee and "arxiv.org/abs/" in ee:
            arx = ee.split("arxiv.org/abs/")[-1]
        year = str(info.get("year") or "")
        out.append(_paper(title=(info.get("title") or "").rstrip("."), authors=names,
                          year=int(year) if year.isdigit() else None, venue=venue, doi=info.get("doi"),
                          arxiv_id=arx, url=ee or info.get("url"), sources=["dblp"]))
    return out


def parse_openreview(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, str):
        data = json.loads(data)
    out = []
    for n in (data or {}).get("notes") or []:
        c = n.get("content") or {}

        def val(k: str) -> Any:
            v = c.get(k)
            return v.get("value") if isinstance(v, dict) else v

        venue = val("venue")
        m = re.search(r"(19|20)\d{2}", venue or "")
        out.append(_paper(title=val("title"), authors=val("authors") or [], year=int(m.group(0)) if m else None,
                          venue=venue, openreview_id=n.get("forum") or n.get("id"),
                          url="https://openreview.net/forum?id=%s" % (n.get("forum") or n.get("id")),
                          abstract=val("abstract"), sources=["openreview"]))
    return out


def parse_crossref(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, str):
        data = json.loads(data)
    msg = (data or {}).get("message") or {}
    items = msg.get("items") if "items" in msg else [msg]
    out = []
    for it in items or []:
        if not isinstance(it, dict) or not it.get("title"):
            continue
        parts = ((it.get("issued") or {}).get("date-parts") or [[None]])[0]
        authors = ["%s %s" % (a.get("given", ""), a.get("family", "")) for a in it.get("author") or []]
        container = it.get("container-title") or []
        venue = container[-1] if container else (it.get("event") or {}).get("name")
        abstract = re.sub(r"<[^>]+>"," ",it.get("abstract") or "").strip() or None
        out.append(_paper(title=(it.get("title") or [""])[0], authors=[a.strip() for a in authors],
                          year=parts[0] if parts else None, venue=venue, abstract=abstract, publication_type=it.get("type"),
                          doi=it.get("DOI"), url=it.get("URL"), citations=it.get("is-referenced-by-count"),
                          sources=["crossref"]))
    return out


# ─── search endpoints ──────────────────────────────────────────────────────

def _url(source: str, query: str, limit: int, year_from: Optional[int]) -> str:
    if source == "arxiv":
        terms = " AND ".join("all:%s" % w for w in re.findall(r"[\w\-]+", query)[:12]) or "all:%s" % query
        return "https://export.arxiv.org/api/query?" + http.qs({"search_query": terms, "start": 0,
                                                                  "max_results": limit, "sortBy": "relevance"})
    if source == "openalex":
        p: Dict[str, object] = {"search": query, "per_page": min(limit, 50)}
        if year_from:
            p["filter"] = "from_publication_date:%d-01-01" % year_from
        if os.environ.get("OPENALEX_API_KEY"):
            p["api_key"] = os.environ["OPENALEX_API_KEY"]
        if os.environ.get("RH_CONTACT_EMAIL"):
            p["mailto"] = os.environ["RH_CONTACT_EMAIL"]
        return "https://api.openalex.org/works?" + http.qs(p)
    if source == "s2":
        p = {"query": query, "limit": min(limit, 100),
             "fields": "title,year,venue,publicationVenue,externalIds,authors,abstract,citationCount,url"}
        if year_from:
            p["year"] = "%d-" % year_from
        return "https://api.semanticscholar.org/graph/v1/paper/search?" + http.qs(p)
    if source == "dblp":
        return "https://dblp.org/search/publ/api?" + http.qs({"q": query, "format": "json", "h": min(limit, 100)})
    if source == "openreview":
        return "https://api2.openreview.net/notes/search?" + http.qs({"term": query, "type": "terms", "content": "all",
                                                                       "source": "forum", "limit": min(limit, 100)})
    if source == "crossref":
        p = {"query.bibliographic": query, "rows": min(limit, 100)}
        if year_from:
            p["filter"] = "from-pub-date:%d" % year_from
        if os.environ.get("RH_CONTACT_EMAIL"):
            p["mailto"] = os.environ["RH_CONTACT_EMAIL"]
        return "https://api.crossref.org/works?" + http.qs(p)
    raise ValueError("unknown source %s" % source)


PARSERS: Dict[str, Callable[[Any], List[Dict[str, Any]]]] = {
    "arxiv": parse_arxiv, "openalex": parse_openalex, "s2": parse_s2, "dblp": parse_dblp,
    "openreview": parse_openreview, "crossref": parse_crossref,
}


def _headers(source: str) -> Dict[str, str]:
    if source == "s2" and os.environ.get("S2_API_KEY"):
        return {"x-api-key": os.environ["S2_API_KEY"]}
    return {}


def status_label(code: int) -> str:
    if code == 200:
        return "ok"
    if code == 429:
        return "rate_limited"
    if http.is_refusal(code):
        return "blocked"
    if code == -1:
        return "network_error"
    return "error"


def search(source: str, query: str, limit: int = 20, year_from: Optional[int] = None) -> Dict[str, Any]:
    url = _url(source, query, limit, year_from)
    code, body = http.get(url, headers=_headers(source), expect="xml" if source == "arxiv" else "json")
    res: Dict[str, Any] = {"source": source, "query": query, "http": code, "status": status_label(code),
                           "papers": [], "error": None}
    if code != 200 or body is None:
        res["error"] = (body or "")[:200] if body and not http.looks_like_challenge(body) else (
            "HTML challenge / access refused" if body else "no response")
        return res
    try:
        papers = PARSERS[source](body)
    except (ValueError, ET.ParseError, AttributeError, TypeError) as exc:
        res["status"], res["error"] = "parse_error", str(exc)[:200]
        return res
    if year_from:
        papers = [p for p in papers if not p.get("year") or p["year"] >= year_from]
    res["papers"] = papers[:limit]
    if not papers:
        res["status"] = "empty"
    return res
