"""Harvesters that fill the atlas. Each returns plain row dicts for `Atlas.import_rows`.

Sources and what they give (verify on your own server: several are rate-limited or need login):
  paperlists   papercopilot/paperlists JSON (GitHub or Hugging Face): titles, abstracts, decisions
               (Poster / Spotlight / Oral / Highlight …) for CVPR/ICCV/ECCV/NeurIPS/ICLR/ICML/AAAI/IJCAI/
               ACM MM and more. Some venue-years lack oral/award flags (e.g. CVPR 2024 marks only
               Poster/Highlight) — `rh atlas status` shows such gaps; fill them with an honors packet.
  openreview   API v2 (api2.openreview.net), falls back to v1 shapes: ICLR / NeurIPS / ICML with the
               decision in content.venue ("ICLR 2024 oral"). Set OPENREVIEW_USERNAME/OPENREVIEW_PASSWORD
               (or OPENREVIEW_TOKEN) if the API asks for login.
  dblp         table-of-contents of a proceedings volume: complete accepted lists with DOIs (no honors).
               Good base list for MICCAI / AAAI / IJCAI / ACM MM before honors are merged in.
  openalex     abstract enrichment by title for rows that lack one.
  csv / jsonl  anything else: official award pages copied by hand, GPT-web honors replies, etc.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from ..lit import http
from ..util import RHError
from .store import norm_title, norm_venue

PAPERLISTS_DIRS = {"CVPR": "cvpr", "ICCV": "iccv", "ECCV": "eccv", "NeurIPS": "nips", "ICLR": "iclr", "ICML": "icml",
                   "AAAI": "aaai", "IJCAI": "ijcai", "ACM-MM": "acmmm", "MICCAI": "miccai", "WACV": "wacv",
                   "CoRL": "corl", "ACL": "acl", "EMNLP": "emnlp"}
OPENREVIEW_VENUEID = {"ICLR": "ICLR.cc/{y}/Conference", "NeurIPS": "NeurIPS.cc/{y}/Conference",
                      "ICML": "ICML.cc/{y}/Conference"}
# DBLP table-of-contents keys; multi-volume proceedings are listed per volume. Best effort — check
# https://dblp.org/db/conf/<x>/ on your server and pass --toc to override.
DBLP_TOC = {"CVPR": ["conf/cvpr/cvpr{y}"], "ICCV": ["conf/iccv/iccv{y}"],
            "ECCV": ["conf/eccv/eccv{y}-%d" % i for i in range(1, 90)],
            "NeurIPS": ["conf/nips/neurips{y}"], "ICLR": ["conf/iclr/iclr{y}"], "ICML": ["conf/icml/icml{y}"],
            "AAAI": ["conf/aaai/aaai{y}"], "IJCAI": ["conf/ijcai/ijcai{y}"], "ACM-MM": ["conf/mm/mm{y}"],
            "MICCAI": ["conf/miccai/miccai{y}-%d" % i for i in range(1, 13)]}


# ─── paperlists ────────────────────────────────────────────────────────────

def paperlists_files(root: Path, venues: List[str], years: List[int]) -> Iterator[Tuple[str, int, Path]]:
    root = Path(root)
    for v in venues:
        d = PAPERLISTS_DIRS.get(norm_venue(v) or "", str(v).lower())
        for y in years:
            p = root / d / ("%s%d.json" % (d, y))
            if p.is_file():
                yield norm_venue(v) or v, y, p


def parse_paperlists(path: Path, venue: str, year: int, honored_only: bool = False) -> List[Dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("papers") or data.get("data") or []
    rows = []
    for e in data:
        if not isinstance(e, dict) or not e.get("title"):
            continue
        status = str(e.get("status") or e.get("decision") or e.get("type") or "")
        track = str(e.get("track") or "")
        if track and track.lower() not in ("main", "conference", "") and not re.search(r"main|conference", track, re.I):
            status = "%s (%s)" % (status, track)  # e.g. Datasets & Benchmarks track stays visible
        from .store import norm_tier

        tier = norm_tier(status)
        if tier is None or (honored_only and tier not in ("award", "oral", "spotlight", "highlight")):
            continue
        orid = None
        m = re.search(r"id=([A-Za-z0-9_\-]+)", str(e.get("openreview") or e.get("site") or ""))
        if m:
            orid = m.group(1)
        rows.append({"venue": venue, "year": year, "title": e["title"], "status": status,
                     "abstract": e.get("abstract") or e.get("tldr"), "authors": e.get("author") or e.get("authors"),
                     "keywords": e.get("keywords") or e.get("primary_area"), "url": e.get("site") or e.get("oa"),
                     "pdf": e.get("pdf"), "arxiv": e.get("arxiv"), "github": e.get("github"), "openreview_id": orid})
    return rows


# ─── OpenReview ────────────────────────────────────────────────────────────

def _val(content: Dict[str, Any], key: str) -> Any:
    v = content.get(key)
    return v.get("value") if isinstance(v, dict) else v


def openreview_token() -> Optional[str]:
    tok = os.environ.get("OPENREVIEW_TOKEN")
    if tok:
        return tok
    user, pw = os.environ.get("OPENREVIEW_USERNAME"), os.environ.get("OPENREVIEW_PASSWORD")
    if not (user and pw):
        return None
    import urllib.request

    req = urllib.request.Request("https://api2.openreview.net/login", method="POST",
                                 data=json.dumps({"id": user, "password": pw}).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "User-Agent": http.user_agent()})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8")).get("token")
    except Exception as exc:  # never echo the password
        raise RHError("OpenReview login failed: %s" % type(exc).__name__)


def parse_openreview_notes(notes: List[Dict[str, Any]], venue: str, year: int) -> List[Dict[str, Any]]:
    rows = []
    for n in notes:
        c = n.get("content") or {}
        title = _val(c, "title")
        status = _val(c, "venue") or ""
        if not title or not status:
            continue
        pdf = _val(c, "pdf")
        rows.append({"venue": venue, "year": year, "title": title, "status": status, "abstract": _val(c, "abstract"),
                     "authors": _val(c, "authors"), "keywords": _val(c, "keywords"),
                     "url": "https://openreview.net/forum?id=%s" % n.get("id") if n.get("id") else None,
                     "pdf": ("https://openreview.net" + pdf) if isinstance(pdf, str) and pdf.startswith("/") else pdf,
                     "openreview_id": n.get("id")})
    return rows


def openreview(venue: str, year: int, venueid: Optional[str] = None, limit: int = 1000,
               max_pages: int = 40) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    venue = norm_venue(venue) or venue
    vid = venueid or OPENREVIEW_VENUEID.get(venue, "").format(y=year)
    if not vid:
        raise RHError("no OpenReview venue id known for %s; pass --venueid" % venue)
    headers = {}
    tok = openreview_token()
    if tok:
        headers["Authorization"] = "Bearer %s" % tok
    rows: List[Dict[str, Any]] = []
    info: Dict[str, Any] = {"venueid": vid, "pages": 0, "status": None}
    for base in ("https://api2.openreview.net/notes", "https://api.openreview.net/notes"):
        rows, offset = [], 0
        for _ in range(max_pages):
            url = "%s?%s" % (base, http.qs({"content.venueid": vid, "limit": limit, "offset": offset}))
            st, body = http.get(url, headers=headers, timeout=60, retries=2)
            info["status"], info["api"] = st, base
            if st != 200 or not body:
                break
            notes = (json.loads(body) or {}).get("notes") or []
            rows += parse_openreview_notes(notes, venue, year)
            info["pages"] += 1
            if len(notes) < limit:
                break
            offset += limit
        if rows:
            break
    if not rows and info["status"] in (401, 403):
        info["hint"] = "OpenReview 拒绝匿名访问：设置 OPENREVIEW_USERNAME/OPENREVIEW_PASSWORD 后重试，或改用 paperlists"
    return rows, info


# ─── DBLP ──────────────────────────────────────────────────────────────────

def parse_dblp(body: str, venue: str, year: int) -> Tuple[List[Dict[str, Any]], int]:
    data = json.loads(body)
    hits = ((data.get("result") or {}).get("hits") or {})
    total = int(hits.get("@total") or 0)
    rows = []
    for h in hits.get("hit") or []:
        info = h.get("info") or {}
        if info.get("type") and "Editorship" in str(info.get("type")):
            continue
        au = (info.get("authors") or {}).get("author") or []
        if isinstance(au, dict):
            au = [au]
        title = re.sub(r"\.$", "", str(info.get("title") or "").strip())
        if not title:
            continue
        rows.append({"venue": venue, "year": int(info.get("year") or year), "title": title, "status": "accepted",
                     "authors": [a.get("text") if isinstance(a, dict) else str(a) for a in au], "doi": info.get("doi"),
                     "url": info.get("ee") or info.get("url")})
    return rows, total


def dblp(venue: str, year: int, tocs: Optional[List[str]] = None) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    venue = norm_venue(venue) or venue
    keys = tocs or [k.format(y=year) for k in DBLP_TOC.get(venue, [])]
    if not keys:
        raise RHError("no DBLP TOC known for %s; pass --toc conf/x/xYEAR" % venue)
    rows: List[Dict[str, Any]] = []
    info: Dict[str, Any] = {"tocs": 0, "status": None}
    misses = 0
    for k in keys:
        f = 0
        got_any = False
        while True:
            q = "toc:db/%s.bht:" % k
            st, body = http.get("https://dblp.org/search/publ/api?%s" % http.qs({"q": q, "h": 1000, "f": f, "format": "json"}),
                                timeout=60, retries=2)
            info["status"] = st
            if st != 200 or not body:
                break
            part, total = parse_dblp(body, venue, year)
            rows += part
            got_any = got_any or bool(part)
            f += 1000
            if f >= total or not part:
                break
        if got_any:
            info["tocs"] += 1
            misses = 0
        else:
            misses += 1
            if misses >= 2 and info["tocs"]:  # past the last volume
                break
    return rows, info


# ─── MICCAI open access (papers.miccai.org) ─────────────────────────────────

_MICCAI_ENTRY = re.compile(r"&bullet;\s*<b>(?P<title>.*?)</b>(?P<rest>.*?)(?=&bullet;\s*<b>|\Z)", re.S)


def parse_miccai_index(html: str, year: int) -> List[Dict[str, Any]]:
    """The yearly index lists every accepted paper (title, PDF, review page, bibtex); no honors."""
    import html as _html

    rows = []
    for m in _MICCAI_ENTRY.finditer(html):
        title = _html.unescape(re.sub(r"<[^>]+>", "", m.group("title"))).strip()
        rest = m.group("rest")
        if not title:
            continue
        pdf = re.search(r'href="(https?://papers\.miccai\.org/[^"]+_paper\.pdf)"', rest)
        page = re.search(r'href="(/miccai-\d{4}/[^"]+\.html)"', rest)
        au = re.search(r"author\s*=\s*\{(.*?)\},", rest, re.S)
        authors = [a.strip() for a in _html.unescape(au.group(1)).split(" and ")] if au else []
        rows.append({"venue": "MICCAI", "year": year, "title": title, "status": "accepted", "authors": authors,
                     "pdf": pdf.group(1) if pdf else None,
                     "url": ("https://papers.miccai.org" + page.group(1)) if page else None})
    return rows


def miccai(year: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    st, body = http.get("https://papers.miccai.org/miccai-%d/" % year, timeout=90, retries=2, expect="html")
    if st != 200 or not body:
        return [], {"status": st}
    return parse_miccai_index(body, year), {"status": st}


# ─── OpenAlex abstract enrichment ──────────────────────────────────────────

def _inverted_to_text(inv: Optional[Dict[str, List[int]]]) -> Optional[str]:
    if not inv:
        return None
    pos = sorted((i, w) for w, idx in inv.items() for i in idx)
    return " ".join(w for _, w in pos) or None


def openalex_abstract(title: str, year: Optional[int] = None) -> Optional[Dict[str, Any]]:
    params: Dict[str, Any] = {"search": title, "per-page": 5}
    if year:
        params["filter"] = "publication_year:%d-%d" % (int(year) - 1, int(year) + 1)
    st, body = http.get("https://api.openalex.org/works?%s" % http.qs(params), timeout=30, retries=1)
    if st != 200 or not body:
        return None
    want = norm_title(title)
    for w in (json.loads(body) or {}).get("results") or []:
        if norm_title(w.get("title") or w.get("display_name")) == want:
            doi = (w.get("doi") or "").replace("https://doi.org/", "") or None
            return {"abstract": _inverted_to_text(w.get("abstract_inverted_index")), "doi": doi}
    return None


# ─── generic files ─────────────────────────────────────────────────────────

def read_table(path: Path, venue: Optional[str] = None, year: Optional[int] = None,
               tier: Optional[str] = None) -> List[Dict[str, Any]]:
    """CSV / TSV / JSON / JSONL with at least a title column (venue/year/tier may come from flags)."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    rows: List[Dict[str, Any]] = []
    if p.suffix.lower() in (".json",):
        data = json.loads(text)
        rows = data if isinstance(data, list) else data.get("papers") or []
    elif p.suffix.lower() in (".jsonl", ".ndjson"):
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    else:
        rd = csv.DictReader(io.StringIO(text), delimiter="\t" if p.suffix.lower() == ".tsv" else ",")
        rows = [{str(k).strip().lower(): (v or "").strip() for k, v in r.items() if k} for r in rd]
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        r = dict(r)
        if venue and not r.get("venue"):
            r["venue"] = venue
        if year and not r.get("year"):
            r["year"] = year
        if tier and not (r.get("tier") or r.get("status")):
            r["tier"] = tier
        out.append(r)
    return out
