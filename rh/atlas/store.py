"""Venue atlas store: honored top-venue papers as a searchable, annotatable SQLite asset.

Location: ``$RH_ATLAS_HOME`` (default ``~/.research-atlas``) → ``atlas.db``. Shared by all projects on
the machine, like the method-card library. Only metadata, abstracts and short digests are stored —
never PDFs — so agents can search thousands of papers without loading any of them into context.

Tables: papers (one row per venue+year+title; the best tier seen across sources wins), digests
(de-jargonized problem / mechanism / transferable, written by GPT-web, an agent or a human), notes
(human or agent ratings and remarks, the "knowledge crystals" that make search better with use),
harvests (what was imported from where, for the coverage report). Full-text search uses SQLite FTS5
when available and a pure-Python BM25 fallback otherwise.
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ..util import RHError, now_iso
from .lexicon import Lexicon

DEFAULT_VENUES = ["CVPR", "ICCV", "ECCV", "NeurIPS", "ICLR", "ICML", "AAAI", "IJCAI", "ACM-MM", "MICCAI"]
CURRENT_YEAR = date.today().year
DEFAULT_YEARS = list(range(CURRENT_YEAR - 5, CURRENT_YEAR))
TIER_RANK = {"award": 5, "oral": 4, "spotlight": 3, "highlight": 3, "poster": 1, "accepted": 1, "unknown": 0}
HONORED = ("award", "oral", "spotlight", "highlight")
TIER_BOOST = {"award": 0.6, "oral": 0.4, "spotlight": 0.25, "highlight": 0.25}
VENUE_ALIASES = {
    "cvpr": "CVPR", "iccv": "ICCV", "eccv": "ECCV", "nips": "NeurIPS", "neurips": "NeurIPS", "iclr": "ICLR",
    "icml": "ICML", "aaai": "AAAI", "ijcai": "IJCAI", "acmmm": "ACM-MM", "acm mm": "ACM-MM", "acm-mm": "ACM-MM",
    "mm": "ACM-MM", "acm multimedia": "ACM-MM", "miccai": "MICCAI", "wacv": "WACV", "acl": "ACL", "emnlp": "EMNLP",
    "kdd": "KDD", "corl": "CoRL", "siggraph": "SIGGRAPH", "tpami": "TPAMI", "tmi": "TMI", "media": "MedIA",
}
STOP = set("a an the of for and or in on with to from by via using towards toward is are we our this that "
           "into under over without based learning deep neural network networks model models method approach".split())


def home() -> Path:
    return Path(os.environ.get("RH_ATLAS_HOME") or Path.home() / ".research-atlas").expanduser()


def norm_venue(v: Any) -> Optional[str]:
    if not v:
        return None
    s = re.sub(r"\b(19|20)\d{2}\b", "", str(v)).strip().lower()
    s = re.sub(r"\s+(conference|main|track|proceedings)$", "", s).strip(" -_,")
    if s in VENUE_ALIASES:
        return VENUE_ALIASES[s]
    from ..lit.venues import top_venue

    tv = top_venue(str(v))
    if tv:
        return VENUE_ALIASES.get(tv.lower(), tv)
    return str(v).strip()[:40] or None


def norm_tier(raw: Any) -> Optional[str]:
    """Map a source's decision string to a tier; None means 'not accepted' (skip the row)."""
    s = str(raw or "").strip().lower()
    if not s:
        return "unknown"
    if re.search(r"reject|withdraw|desk|not accepted|under review|submitted", s):
        return None
    if re.search(r"best (student )?paper|award|outstanding|honou?rable mention|test of time|\bwinner\b", s):
        return "award"
    if "oral" in s:
        return "oral"
    if "spotlight" in s:
        return "spotlight"
    if "highlight" in s:
        return "highlight"
    if "poster" in s:
        return "poster"
    if re.search(r"accept|main|conference|publish|findings", s):
        return "accepted"
    return "unknown"


def norm_title(t: Any) -> str:
    from ..lit.sources import norm_title as nt

    return nt(str(t or ""))[:160]


SCHEMA = """
CREATE TABLE IF NOT EXISTS papers(
  id INTEGER PRIMARY KEY, key TEXT UNIQUE, venue TEXT, year INTEGER, title TEXT, ntitle TEXT,
  abstract TEXT, authors TEXT, keywords TEXT, tier TEXT, status_raw TEXT, url TEXT, pdf TEXT,
  arxiv_id TEXT, doi TEXT, openreview_id TEXT, code TEXT, domains TEXT, mechanisms TEXT,
  sources TEXT, added TEXT, updated TEXT);
CREATE INDEX IF NOT EXISTS ix_papers_vy ON papers(venue, year);
CREATE INDEX IF NOT EXISTS ix_papers_nt ON papers(ntitle);
CREATE TABLE IF NOT EXISTS digests(
  id INTEGER PRIMARY KEY, paper_id INTEGER, problem TEXT, mechanism TEXT, transferable TEXT,
  assumption TEXT, domain TEXT, by TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS notes(
  id INTEGER PRIMARY KEY, paper_id INTEGER, text TEXT, rating INTEGER, by TEXT, project TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS harvests(
  id INTEGER PRIMARY KEY, source TEXT, venue TEXT, year INTEGER, added INTEGER, updated INTEGER,
  skipped INTEGER, tiers TEXT, at TEXT, note TEXT);
"""


class Atlas:
    def __init__(self, path: Optional[Path] = None, *, read_only=False):
        self.home = Path(path).parent if path else home()
        self.path = Path(path) if path else self.home / "atlas.db"
        if read_only:
            self.db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
            self.fts = bool(self.db.execute("SELECT 1 FROM sqlite_master WHERE name='pfts'").fetchone())
        else:
            self.home.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(str(self.path), timeout=30)
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.executescript(SCHEMA)
            self.fts = self._init_fts()
        self.db.row_factory = sqlite3.Row
        self.lex = Lexicon(self.home)

    def close(self) -> None:
        self.db.close()

    def __enter__(self) -> "Atlas":
        return self

    def __exit__(self, *a: Any) -> None:
        self.close()

    def _init_fts(self) -> bool:
        if os.environ.get("RH_ATLAS_NO_FTS") == "1":
            return False
        try:
            self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS pfts USING fts5(title, abstract, keywords, extra, "
                            "tokenize='porter unicode61')")
            return True
        except sqlite3.OperationalError:
            return False

    # ── writing ──────────────────────────────────────────────────────────
    def _extra_text(self, pid: int) -> str:
        parts = []
        for r in self.db.execute("SELECT problem, mechanism, transferable, assumption FROM digests WHERE paper_id=?", (pid,)):
            parts += [x for x in r if x]
        for r in self.db.execute("SELECT text FROM notes WHERE paper_id=?", (pid,)):
            parts.append(r[0] or "")
        return " ".join(parts)

    def _reindex(self, pid: int) -> None:
        if not self.fts:
            return
        r = self.db.execute("SELECT title, abstract, keywords FROM papers WHERE id=?", (pid,)).fetchone()
        self.db.execute("DELETE FROM pfts WHERE rowid=?", (pid,))
        if r:
            self.db.execute("INSERT INTO pfts(rowid, title, abstract, keywords, extra) VALUES(?,?,?,?,?)",
                            (pid, r["title"] or "", r["abstract"] or "", r["keywords"] or "", self._extra_text(pid)))

    def upsert(self, row: Dict[str, Any], source: str, require_known_venue: bool = False) -> str:
        """Insert or merge one paper; returns 'added' | 'updated' | 'skipped'."""
        title = str(row.get("title") or "").strip()
        venue = norm_venue(row.get("venue"))
        try:
            year = int(str(row.get("year") or "").strip()[:4])
        except ValueError:
            year = 0
        tier = norm_tier(row.get("tier") or row.get("status") or row.get("decision"))
        if not title or not venue or not year or tier is None:
            return "skipped"
        if require_known_venue and venue not in DEFAULT_VENUES and venue not in VENUE_ALIASES.values():
            return "skipped"
        nt = norm_title(title)
        key = "%s|%d|%s" % (venue, year, nt)
        authors = row.get("authors") or row.get("author") or ""
        if isinstance(authors, list):
            authors = ", ".join(str(a) for a in authors)
        kw = row.get("keywords") or ""
        if isinstance(kw, list):
            kw = "; ".join(str(k) for k in kw)
        fields = {"abstract": (row.get("abstract") or "").strip() or None, "authors": str(authors)[:2000] or None,
                  "keywords": str(kw)[:2000] or None, "url": row.get("url") or row.get("site") or row.get("oa") or None,
                  "pdf": row.get("pdf") or None, "arxiv_id": row.get("arxiv_id") or row.get("arxiv") or None,
                  "doi": row.get("doi") or None, "openreview_id": row.get("openreview_id") or None,
                  "code": row.get("code") or row.get("github") or None}
        cur = self.db.execute("SELECT * FROM papers WHERE key=?", (key,)).fetchone()
        now = now_iso()
        if cur is None:
            tags = self.lex.tag(title, fields["abstract"], fields["keywords"])
            c = self.db.execute(
                "INSERT INTO papers(key, venue, year, title, ntitle, abstract, authors, keywords, tier, status_raw, url, pdf, "
                "arxiv_id, doi, openreview_id, code, domains, mechanisms, sources, added, updated) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (key, venue, year, title, nt, fields["abstract"], fields["authors"], fields["keywords"], tier,
                 str(row.get("status") or row.get("tier") or "")[:80], fields["url"], fields["pdf"], fields["arxiv_id"],
                 fields["doi"], fields["openreview_id"], fields["code"], ",".join(tags["domains"]),
                 ",".join(tags["mechanisms"]), source, now, now))
            self._reindex(int(c.lastrowid))
            return "added"
        changes: Dict[str, Any] = {}
        if TIER_RANK.get(tier, 0) > TIER_RANK.get(cur["tier"], 0):
            changes["tier"] = tier
            changes["status_raw"] = str(row.get("status") or row.get("tier") or "")[:80]
        for k, v in fields.items():
            if v and not cur[k]:
                changes[k] = v
        srcs = [s for s in (cur["sources"] or "").split(",") if s]
        if source not in srcs:
            changes["sources"] = ",".join(srcs + [source])
        if not changes:
            return "skipped"
        if "abstract" in changes or "keywords" in changes:
            tags = self.lex.tag(title, changes.get("abstract") or cur["abstract"], changes.get("keywords") or cur["keywords"])
            changes["domains"], changes["mechanisms"] = ",".join(tags["domains"]), ",".join(tags["mechanisms"])
        changes["updated"] = now
        self.db.execute("UPDATE papers SET %s WHERE id=?" % ", ".join("%s=?" % k for k in changes),
                        list(changes.values()) + [cur["id"]])
        self._reindex(int(cur["id"]))
        return "updated"

    def import_rows(self, rows: Iterable[Dict[str, Any]], source: str, require_known_venue: bool = False,
                    note: str = "") -> Dict[str, Any]:
        stats: Counter = Counter()
        cells: Dict[Tuple[str, int], Counter] = defaultdict(Counter)
        with self.db:
            for r in rows:
                res = self.upsert(r, source, require_known_venue)
                stats[res] += 1
                v, y = norm_venue(r.get("venue")), r.get("year")
                if res != "skipped" and v and y:
                    cells[(v, int(str(y)[:4]))][norm_tier(r.get("tier") or r.get("status")) or "?"] += 1
            for (v, y), c in cells.items():
                self.db.execute("INSERT INTO harvests(source, venue, year, added, updated, skipped, tiers, at, note) "
                                "VALUES(?,?,?,?,?,?,?,?,?)", (source, v, y, sum(c.values()), 0, 0,  # rows accepted for this cell
                                                             json.dumps(dict(c)), now_iso(), note))
        return {"added": stats["added"], "updated": stats["updated"], "skipped": stats["skipped"]}

    def find(self, venue: Any, year: Any, title: Any) -> Optional[sqlite3.Row]:
        v = norm_venue(venue)
        try:
            y = int(str(year or "").strip()[:4])
        except ValueError:
            return None
        nt = norm_title(title)
        if not v or not nt:
            return None
        return self.db.execute("SELECT * FROM papers WHERE key=?", ("%s|%d|%s" % (v, y, nt),)).fetchone()

    def base_size(self, venue: Any, year: int) -> int:
        """Papers in a venue-year that came from a base list (anything but a GPT-web reply)."""
        v = norm_venue(venue)
        rows = self.db.execute("SELECT sources FROM papers WHERE venue=? AND year=?", (v, int(year)))
        return sum(1 for (s,) in rows if any(x and not x.startswith("gpt-web:") for x in (s or "").split(",")))

    def resolve(self, ref: Any) -> Optional[sqlite3.Row]:
        s = str(ref).strip()
        if s.lower().startswith("atlas:"):  # the form search results print
            s = s[6:].strip()
        if s.isdigit():
            return self.db.execute("SELECT * FROM papers WHERE id=?", (int(s),)).fetchone()
        r = self.db.execute("SELECT * FROM papers WHERE key=?", (s,)).fetchone()
        if r:
            return r
        nt = norm_title(s)
        return self.db.execute("SELECT * FROM papers WHERE ntitle=? ORDER BY year DESC", (nt,)).fetchone() if nt else None

    def add_digest(self, ref: Any, problem: str = "", mechanism: str = "", transferable: str = "",
                   assumption: str = "", domain: str = "", by: str = "human") -> int:
        r = self.resolve(ref)
        if r is None:
            raise RHError("atlas paper %r not found" % ref)
        with self.db:
            self.db.execute("INSERT INTO digests(paper_id, problem, mechanism, transferable, assumption, domain, by, at) "
                            "VALUES(?,?,?,?,?,?,?,?)", (r["id"], problem, mechanism, transferable, assumption, domain, by, now_iso()))
            self._reindex(int(r["id"]))
        return int(r["id"])

    def import_digests(self, rows: Iterable[Dict[str, Any]], by: str) -> Dict[str, int]:
        ok = bad = 0
        for d in rows:
            ref = d.get("atlas_id") or d.get("id") or d.get("title")
            if not ref or not any(d.get(k) for k in ("problem", "mechanism", "transferable")):
                bad += 1
                continue
            try:
                self.add_digest(ref, *(str(d.get(k) or "") for k in ("problem", "mechanism", "transferable",
                                                                       "assumption", "domain")), by=by)
                ok += 1
            except RHError:
                bad += 1
        return {"digests_added": ok, "digests_skipped": bad}

    def add_note(self, ref: Any, text: str, rating: Optional[int], by: str, project: str = "") -> int:
        r = self.resolve(ref)
        if r is None:
            raise RHError("atlas paper %r not found" % ref)
        if rating is not None and not 1 <= int(rating) <= 5:
            raise RHError("rating must be 1–5")
        with self.db:
            self.db.execute("INSERT INTO notes(paper_id, text, rating, by, project, at) VALUES(?,?,?,?,?,?)",
                            (r["id"], text, rating, by, project, now_iso()))
            self._reindex(int(r["id"]))
        return int(r["id"])

    # ── reading ──────────────────────────────────────────────────────────
    def paper(self, ref: Any) -> Dict[str, Any]:
        r = self.resolve(ref)
        if r is None:
            raise RHError("atlas paper %r not found" % ref)
        out = dict(r)
        out["digests"] = [dict(x) for x in self.db.execute("SELECT * FROM digests WHERE paper_id=? ORDER BY id DESC", (r["id"],))]
        out["notes"] = [dict(x) for x in self.db.execute("SELECT * FROM notes WHERE paper_id=? ORDER BY id DESC", (r["id"],))]
        return out

    @staticmethod
    def _tokens(q: str) -> List[str]:
        return [t for t in re.findall(r"[a-z0-9]+", q.lower()) if t not in STOP and len(t) > 1]

    def _filters(self, venues: Optional[List[str]], years: Optional[List[int]], tiers: Optional[List[str]],
                 domain: Optional[str], not_domain: Optional[str], mechanism: Optional[str]) -> Tuple[str, List[Any]]:
        w, a = [], []
        if venues:
            vs = [norm_venue(v) for v in venues]
            w.append("p.venue IN (%s)" % ",".join("?" * len(vs)))
            a += vs
        if years:
            w.append("p.year IN (%s)" % ",".join("?" * len(years)))
            a += list(years)
        if tiers:
            w.append("p.tier IN (%s)" % ",".join("?" * len(tiers)))
            a += list(tiers)
        if domain:
            w.append("(',' || p.domains || ',') LIKE ?")
            a.append("%%,%s,%%" % domain)
        if not_domain:
            w.append("(',' || COALESCE(p.domains,'') || ',') NOT LIKE ?")
            a.append("%%,%s,%%" % not_domain)
        if mechanism:
            w.append("(',' || p.mechanisms || ',') LIKE ?")
            a.append("%%,%s,%%" % mechanism)
        return (" AND ".join(w), a)

    def search(self, query: str, venues: Optional[List[str]] = None, years: Optional[List[int]] = None,
               tiers: Optional[List[str]] = None, domain: Optional[str] = None, not_domain: Optional[str] = None,
               mechanism: Optional[str] = None, top: int = 15) -> List[Dict[str, Any]]:
        toks = self._tokens(query)
        where, args = self._filters(venues, years, tiers, domain, not_domain, mechanism)
        scored: List[Tuple[float, sqlite3.Row]] = []
        if toks and self.fts:
            match = " OR ".join('"%s"' % t for t in toks)
            sql = ("SELECT p.*, -bm25(pfts, 8.0, 2.0, 3.0, 2.5) AS s FROM pfts JOIN papers p ON p.id = pfts.rowid "
                   "WHERE pfts MATCH ?%s ORDER BY bm25(pfts, 8.0, 2.0, 3.0, 2.5) LIMIT 400"
                   % ((" AND " + where) if where else ""))
            scored = [(float(r["s"]), r) for r in self.db.execute(sql, [match] + args)]
        elif toks:
            scored = self._py_bm25(toks, where, args)
        elif query.strip():  # e.g. a Chinese query: substring match on digests and notes
            like = "%%%s%%" % query.strip()
            sql = ("SELECT p.*, 1.0 AS s FROM papers p WHERE (p.id IN (SELECT paper_id FROM digests WHERE problem LIKE ? "
                   "OR mechanism LIKE ? OR transferable LIKE ?) OR p.id IN (SELECT paper_id FROM notes WHERE text LIKE ?))%s LIMIT 400"
                   % ((" AND " + where) if where else ""))
            scored = [(1.0, r) for r in self.db.execute(sql, [like] * 4 + args)]
        ratings = {r[0]: r[1] for r in self.db.execute("SELECT paper_id, AVG(rating) FROM notes WHERE rating IS NOT NULL GROUP BY paper_id")}
        out = []
        for s, r in scored:
            boost = 1.0 + TIER_BOOST.get(r["tier"], 0.0)
            if r["id"] in ratings:
                boost += 0.25 * (float(ratings[r["id"]]) - 3.0)  # human taste counts
            out.append((s * boost, r))
        out.sort(key=lambda x: -x[0])
        res = []
        for s, r in out[:top]:
            d = dict(r)
            d["score"] = round(s, 3)
            d["rating"] = ratings.get(r["id"])
            dg = self.db.execute("SELECT problem, mechanism, transferable, by FROM digests WHERE paper_id=? ORDER BY id DESC LIMIT 1",
                                 (r["id"],)).fetchone()
            d["digest"] = dict(dg) if dg else None
            d["notes"] = [dict(x) for x in self.db.execute("SELECT text, rating, by FROM notes WHERE paper_id=? ORDER BY id DESC LIMIT 3",
                                                           (r["id"],))]
            res.append(d)
        return res

    def _py_bm25(self, toks: List[str], where: str, args: List[Any]) -> List[Tuple[float, sqlite3.Row]]:
        like = " OR ".join(["(p.title || ' ' || COALESCE(p.abstract,'') || ' ' || COALESCE(p.keywords,'')) LIKE ?"] * len(toks))
        sql = "SELECT p.* FROM papers p WHERE (%s)%s LIMIT 5000" % (like, (" AND " + where) if where else "")
        rows = list(self.db.execute(sql, ["%%%s%%" % t for t in toks] + args))
        n = max(1, self.db.execute("SELECT COUNT(*) FROM papers").fetchone()[0])
        docs = [(r, re.findall(r"[a-z0-9]+", ("%s %s %s %s" % (r["title"], r["title"], r["abstract"] or "",
                                                                 r["keywords"] or "")).lower())) for r in rows]
        avg = sum(len(d) for _, d in docs) / max(1, len(docs))
        df = {t: sum(1 for _, d in docs if t in d) for t in toks}
        out = []
        for r, d in docs:
            c = Counter(d)
            s = 0.0
            for t in toks:
                if c[t]:
                    idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                    s += idf * c[t] * 2.2 / (c[t] + 1.2 * (0.25 + 0.75 * len(d) / max(1.0, avg)))
            if s > 0:
                out.append((s, r))
        return out

    def coverage(self, venues: Optional[List[str]] = None, years: Optional[List[int]] = None) -> Dict[str, Any]:
        venues = [norm_venue(v) for v in (venues or DEFAULT_VENUES)]
        years = list(years or DEFAULT_YEARS)
        cells = {}
        for v in venues:
            for y in years:
                c = {t: n for t, n in self.db.execute("SELECT tier, COUNT(*) FROM papers WHERE venue=? AND year=? GROUP BY tier", (v, y))}
                srcs = sorted({s for (row,) in self.db.execute("SELECT sources FROM papers WHERE venue=? AND year=?", (v, y))
                               for s in (row or "").split(",") if s})
                dig = self.db.execute("SELECT COUNT(DISTINCT d.paper_id) FROM digests d JOIN papers p ON p.id=d.paper_id "
                                      "WHERE p.venue=? AND p.year=?", (v, y)).fetchone()[0]
                honored = sum(c.get(t, 0) for t in HONORED)
                missing = []
                if not honored:
                    missing.append("no-honors")
                if not c.get("award"):
                    missing.append("no-award")
                if not c.get("oral"):
                    missing.append("no-oral")
                with_abs = self.db.execute("SELECT COUNT(*) FROM papers WHERE venue=? AND year=? AND abstract IS NOT NULL",
                                           (v, y)).fetchone()[0]
                # A non-empty import does not prove that the whole proceedings or all honors are present.
                off_year = (v == "ICCV" and y % 2 == 0) or (v == "ECCV" and y % 2 == 1)
                if off_year:
                    missing = ["check-year"] if c else []
                cells["%s %d" % (v, y)] = {"venue": v, "year": y, "off_year": off_year,
                                           "tiers": c, "honored": honored, "sources": srcs,
                                           "digests": dig, "abstracts": with_abs, "total": sum(c.values()), "missing": missing}
        total = self.db.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
        return {"db": str(self.path), "fts": self.fts, "total": total, "venues": venues, "years": years, "cells": cells}

    def gaps(self, domain: str, min_tier: str = "spotlight", years: Optional[List[int]] = None,
             min_count: int = 5, top: int = 15) -> Dict[str, Any]:
        """Mechanisms common in honored papers outside `domain` but rare inside it (borrowing candidates)."""
        ok = [t for t, r in TIER_RANK.items() if r >= TIER_RANK.get(min_tier, 3)]
        sql = "SELECT id, year, domains, mechanisms, title, venue, tier FROM papers WHERE tier IN (%s)" % ",".join("?" * len(ok))
        args: List[Any] = list(ok)
        if years:
            sql += " AND year IN (%s)" % ",".join("?" * len(years))
            args += list(years)
        rows = list(self.db.execute(sql, args))
        inside = [r for r in rows if domain in (r["domains"] or "").split(",")]
        outside = [r for r in rows if domain not in (r["domains"] or "").split(",")]
        if not rows:
            return {"domain": domain, "n_in": 0, "n_out": 0, "candidates": [], "note": "atlas is empty"}
        latest = max(r["year"] for r in rows)
        cin = Counter(m for r in inside for m in (r["mechanisms"] or "").split(",") if m)
        cout = Counter(m for r in outside for m in (r["mechanisms"] or "").split(",") if m)
        recent = Counter(m for r in outside if r["year"] >= latest - 1 for m in (r["mechanisms"] or "").split(",") if m)
        n_rec = max(1, sum(1 for r in outside if r["year"] >= latest - 1))
        n_old = max(1, len(outside) - n_rec)
        cands = []
        for m, k in cout.items():
            if k < min_count:
                continue
            s_out = k / max(1, len(outside))
            s_in = cin.get(m, 0) / max(1, len(inside))
            lift = (s_out + 1e-3) / (s_in + 1e-3)
            trend = (recent[m] / n_rec) / max(1e-3, (k - recent[m]) / n_old)
            ex = [dict(title=r["title"], venue=r["venue"], year=r["year"], tier=r["tier"], id=r["id"]) for r in
                  sorted((r for r in outside if m in (r["mechanisms"] or "").split(",")),
                         key=lambda r: (-TIER_RANK.get(r["tier"], 0), -r["year"]))[:4]]
            cands.append({"mechanism": m, "share_out": round(s_out, 4), "share_in": round(s_in, 4), "n_out": k,
                          "n_in": cin.get(m, 0), "lift": round(lift, 2), "trend": round(trend, 2),
                          "score": round(s_out * math.log(1 + lift) * (1 + 0.3 * min(trend, 3)), 5), "examples": ex})
        cands.sort(key=lambda c: -c["score"])
        return {"domain": domain, "n_in": len(inside), "n_out": len(outside), "min_tier": min_tier,
                "candidates": cands[:top]}

    def digest_batch(self, n: int = 100, tiers: Optional[List[str]] = None, domain: Optional[str] = None,
                     not_domain: Optional[str] = None, venues: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        where, args = self._filters(venues, None, list(tiers or HONORED), domain, not_domain, None)
        sql = ("SELECT p.id, p.venue, p.year, p.tier, p.title, p.abstract FROM papers p WHERE p.id NOT IN "
               "(SELECT paper_id FROM digests) AND p.abstract IS NOT NULL%s ORDER BY p.year DESC, p.id LIMIT ?"
               % ((" AND " + where) if where else ""))
        return [{"atlas_id": r["id"], "venue": r["venue"], "year": r["year"], "tier": r["tier"], "title": r["title"],
                 "abstract": (r["abstract"] or "")[:1500]} for r in self.db.execute(sql, args + [n])]

    def missing_abstracts(self, limit: int = 200, tiers: Optional[List[str]] = None) -> List[sqlite3.Row]:
        t = list(tiers or HONORED)
        return list(self.db.execute("SELECT * FROM papers WHERE abstract IS NULL AND tier IN (%s) ORDER BY year DESC LIMIT ?"
                                    % ",".join("?" * len(t)), t + [limit]))

    def set_abstract(self, pid: int, abstract: str, extra: Optional[Dict[str, Any]] = None) -> None:
        r = self.db.execute("SELECT * FROM papers WHERE id=?", (pid,)).fetchone()
        if r is None:
            return
        tags = self.lex.tag(r["title"], abstract, r["keywords"])
        ch = {"abstract": abstract, "domains": ",".join(tags["domains"]), "mechanisms": ",".join(tags["mechanisms"]),
              "updated": now_iso()}
        for k, v in (extra or {}).items():
            if v and not r[k]:
                ch[k] = v
        with self.db:
            self.db.execute("UPDATE papers SET %s WHERE id=?" % ", ".join("%s=?" % k for k in ch), list(ch.values()) + [pid])
            self._reindex(pid)

    def retag(self) -> int:
        n = 0
        with self.db:
            for r in list(self.db.execute("SELECT id, title, abstract, keywords FROM papers")):
                t = self.lex.tag(r["title"], r["abstract"], r["keywords"])
                self.db.execute("UPDATE papers SET domains=?, mechanisms=? WHERE id=?",
                                (",".join(t["domains"]), ",".join(t["mechanisms"]), r["id"]))
                n += 1
        return n


def triage_honors(rows: Iterable[Dict[str, Any]], source: str) -> Dict[str, Any]:
    """Honors claims from a GPT-web reply may only upgrade papers already in an official base list.

    matched → tier upgraded in place; the venue-year has a base list but the title is absent → unmatched
    (likely invented or mis-titled); the venue-year has no base list yet → to_verify (caller checks the
    title against real metadata before adding it).
    """
    out: Dict[str, Any] = {"matched": 0, "unmatched": [], "to_verify": []}
    with Atlas() as a:
        for r in rows:
            title = str(r.get("title") or "").strip()
            try:
                year = int(str(r.get("year") or "").strip()[:4])
            except ValueError:
                year = 0
            if not title or not year or not norm_venue(r.get("venue")) or \
                    norm_tier(r.get("tier")) in (None, "poster", "accepted", "unknown"):
                out["unmatched"].append(dict(r, reason="字段不全或不是荣誉档位"))
                continue
            if a.find(r.get("venue"), r.get("year"), title) is not None:
                with a.db:
                    a.upsert(r, source)
                out["matched"] += 1
            elif a.base_size(r.get("venue"), year):
                out["unmatched"].append(dict(r, reason="该会议年份的官方底表里没有这个标题"))
            else:
                out["to_verify"].append(r)
    return out


def import_rows(rows: Iterable[Dict[str, Any]], source: str, require_known_venue: bool = False) -> Dict[str, Any]:
    with Atlas() as a:
        return a.import_rows(rows, source, require_known_venue)


def import_digests(rows: Iterable[Dict[str, Any]], by: str) -> Dict[str, int]:
    with Atlas() as a:
        return a.import_digests(rows, by)
