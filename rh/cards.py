"""Cross-project method cards (`~/.research-cards`, override with RH_CARDS_HOME).

A card distils one paper into the parts that transfer between projects: the pain it solves, the
implicit assumption it challenges, its mechanism as de-jargonized math, where it breaks, what can
be reused, and how reproducible the code is. Plain Markdown files, BM25 search, no vector DB.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .util import RHError, as_list, atomic_write, file_lock, find_project, now_iso, read_doc, read_json, slugify, write_doc, write_json

SECTIONS: List[Tuple[str, str, str]] = [
    ("pain", "痛点", "它解决的具体失败/限制是什么（用现象描述，而不是“性能不好”）"),
    ("assumption", "被挑战的隐含假设", "前人默认成立、但它指出不成立的那个假设"),
    ("mechanism", "核心机制的数学抽象", "去掉领域术语后的数学/结构描述：优化目标、先验、约束或统计量"),
    ("boundary", "适用边界与失效条件", "什么数据/设定下它会失效（作者承认的 + 你推断的）"),
    ("transferable", "可迁移模块", "哪个部件可以搬到别的问题上；搬过去需要满足什么前提"),
    ("repro", "源码可复现性评分", "0–5 分并写理由：代码是否开源、是否能跑、默认配置是否与论文一致"),
    ("relation", "与我们课题的关系", "可选：它和我们哪个 OBS/H/I 相关"),
]
REQUIRED = ("pain", "assumption", "mechanism", "boundary", "transferable", "repro")
PLACEHOLDER = "（待填写）"


def home() -> Path:
    return Path(os.environ.get("RH_CARDS_HOME", str(Path.home() / ".research-cards"))).expanduser()


def cards_dir() -> Path:
    return home() / "cards"


def card_path(slug: str) -> Path:
    slug = slug[5:] if slug.startswith("CARD:") else slug
    p = cards_dir() / ("%s.md" % slug)
    if not p.is_file():
        raise RHError("card %s not found" % slug)
    return p


def make_slug(title: str, authors: List[str], year: Optional[int]) -> str:
    sur = ""
    if authors:
        sur = re.sub(r"[^A-Za-z]", "", str(authors[0]).split()[-1]).lower() if str(authors[0]).split() else ""
    words = [w for w in re.findall(r"[A-Za-z0-9]+|[一-鿿]+", title or "") if w.lower() not in
             ("a", "an", "the", "of", "for", "on", "in", "with", "and", "to", "via", "using")]
    return slugify("%s%s-%s" % (sur, year or "", "-".join(words[:4])), 48)


def render_body(title: str, fields: Dict[str, str], mechanism_only: bool = False) -> str:
    L = ["# %s" % title, ""]
    for key, label, hint in SECTIONS:
        if mechanism_only and key in ("repro", "relation"):
            continue
        L += ["## %s" % label, "<!-- %s -->" % hint, (fields.get(key) or PLACEHOLDER).strip(), ""]
    L += ["## 笔记", "", ""]
    return "\n".join(L)


def parse_sections(body: str) -> Dict[str, str]:
    by_label = {label: key for key, label, _ in SECTIONS}
    out: Dict[str, str] = {}
    cur = None
    buf: List[str] = []
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            if cur:
                out[cur] = "\n".join(buf).strip()
            cur, buf = by_label.get(m.group(1)), []
            continue
        if cur and not line.strip().startswith("<!--"):
            buf.append(line)
    if cur:
        out[cur] = "\n".join(buf).strip()
    return out


def set_sections(body: str, updates: Dict[str, str]) -> str:
    labels = {key: label for key, label, _ in SECTIONS}
    for key, text in updates.items():
        label = labels[key]
        pat = re.compile(r"(^##\s+%s\s*\n(?:<!--.*?-->\s*\n)?)(.*?)(?=^##\s|\Z)" % re.escape(label), re.S | re.M)
        if pat.search(body):
            body = pat.sub(lambda m: m.group(1) + text.strip() + "\n\n", body, count=1)
        else:
            body = body.rstrip() + "\n\n## %s\n%s\n" % (label, text.strip())
    return body


def completeness(body: str) -> List[str]:
    secs = parse_sections(body)
    return [k for k in REQUIRED if len((secs.get(k) or "").replace(PLACEHOLDER, "").strip()) < 15]


def all_cards() -> List[Tuple[Dict[str, Any], str, Path]]:
    d = cards_dir()
    out = []
    if d.is_dir():
        for p in sorted(d.glob("*.md")):
            try:
                meta, body = read_doc(p)
            except Exception:
                continue
            out.append((meta, body, p))
    return out


def find_duplicate(title: Optional[str], doi: Optional[str], arxiv_id: Optional[str],
                   threshold: float = 0.92, scope: Optional[str] = None,
                   project: Optional[Path] = None) -> Optional[str]:
    from .lit.sources import norm_arxiv, norm_doi, norm_title

    doi, arxiv_id, nt = norm_doi(doi), norm_arxiv(arxiv_id), norm_title(title)
    for meta, _, p in all_cards():
        if scope and meta.get("card_scope", "algo_full") != scope:
            owners = set(as_list(meta.get("projects")))
            generated = meta.get("source", "").startswith("web ") or meta.get("source") == "lit add"
            if not generated or owners != {str(project)}:
                continue
        if doi and norm_doi(meta.get("doi")) == doi:
            return p.stem
        if arxiv_id and norm_arxiv(meta.get("arxiv_id")) == arxiv_id:
            return p.stem
        if nt and difflib.SequenceMatcher(None, nt, norm_title(meta.get("title"))).ratio() >= threshold:
            return p.stem
    return None


def add(title: str, authors: Optional[List[str]] = None, year: Optional[int] = None, venue: Optional[str] = None,
        doi: Optional[str] = None, arxiv_id: Optional[str] = None, url: Optional[str] = None,
        code_url: Optional[str] = None, tags: Optional[List[str]] = None, abstraction_tags: Optional[List[str]] = None,
        fields: Optional[Dict[str, str]] = None, source: Optional[str] = None, verified: str = "unknown",
        extra: Optional[Dict[str, Any]] = None, force: bool = False, scope: Optional[str] = None,
        project: Optional[Path] = None) -> Tuple[str, Path, bool]:
    """Create a card; returns (slug, path, created). Existing duplicates are returned instead of re-created."""
    if not title or not title.strip():
        raise RHError("card needs a title")
    d = cards_dir()
    d.mkdir(parents=True, exist_ok=True)
    with file_lock(home() / ".locks" / "cards.lock"):
        dup = None if force else find_duplicate(title, doi, arxiv_id, scope=scope, project=project)
        if dup:
            return dup, d / ("%s.md" % dup), False
        slug = make_slug(title, authors or [], year)
        base, i = slug, 2
        while (d / ("%s.md" % slug)).exists():
            slug, i = "%s-%d" % (base, i), i + 1
        meta: Dict[str, Any] = {"id": "CARD:%s" % slug, "title": title.strip(), "authors": list(authors or [])[:8],
                                "year": year, "venue": venue, "doi": doi, "arxiv_id": arxiv_id, "url": url,
                                "code_url": code_url, "tags": list(tags or []), "abstraction_tags": list(abstraction_tags or []),
                                "verified": verified, "source": source, "projects": [], "status": "draft",
                                "created": now_iso(), "updated": now_iso(), "author": os.environ.get("RH_AGENT", "human")}
        if scope:
            meta["card_scope"] = scope
        for k, v in (extra or {}).items():
            if v is not None:
                meta[k] = v
        meta = {k: v for k, v in meta.items() if v not in (None, "")}
        body = render_body(title.strip(), fields or {})
        if not completeness(body):
            meta["status"] = "complete"
        p = d / ("%s.md" % slug)
        write_doc(p, meta, body)
    return slug, p, True


def fill(slug: str, updates: Dict[str, str], meta_updates: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    p = card_path(slug)
    meta, body = read_doc(p)
    body = set_sections(body, {k: v for k, v in updates.items() if v})
    for k, v in (meta_updates or {}).items():
        if v not in (None, "", []):
            meta[k] = v
    missing = completeness(body)
    meta["status"] = "complete" if not missing else "draft"
    meta["updated"] = now_iso()
    write_doc(p, meta, body)
    return {"slug": p.stem, "status": meta["status"], "missing": missing}


# ─── search (BM25 over fields, CJK bigrams) ─────────────────────────────────

def tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    toks = re.findall(r"[a-z0-9]+", text)
    for run in re.findall(r"[一-鿿]+", text):
        toks += [run[i:i + 2] for i in range(max(1, len(run) - 1))]
    return [t for t in toks if t not in ("the", "of", "and", "a", "an", "to", "for", "in", "on", "with", "is")]


def _doc_tokens(meta: Dict[str, Any], body: str) -> List[str]:
    secs = parse_sections(body)
    toks = tokenize(str(meta.get("title"))) * 2
    toks += tokenize(" ".join(str(x) for x in as_list(meta.get("tags")) + as_list(meta.get("abstraction_tags")))) * 2
    toks += tokenize(secs.get("mechanism", "")) * 2 + tokenize(secs.get("assumption", "")) * 2
    toks += tokenize(body)
    return toks


def _index() -> Dict[str, Any]:
    path = home() / "index.json"
    idx = read_json(path, {}) or {}
    docs = idx.get("docs") or {}
    fresh: Dict[str, Any] = {}
    changed = False
    for meta, body, p in all_cards():
        if meta.get("card_scope") not in (None, "algo_full", "algo_idea"):
            continue
        mt = p.stat().st_mtime
        old = docs.get(p.stem)
        if old and old.get("mtime") == mt:
            fresh[p.stem] = old
            continue
        changed = True
        fresh[p.stem] = {"mtime": mt, "tf": dict(Counter(_doc_tokens(meta, body))), "title": meta.get("title"),
                         "year": meta.get("year"), "venue": meta.get("venue"), "status": meta.get("status"),
                         "tags": as_list(meta.get("tags")), "abstraction_tags": as_list(meta.get("abstraction_tags")),
                         "verified": meta.get("verified")}
    if changed or set(fresh) != set(docs):
        try:
            write_json(path, {"version": 1, "docs": fresh})
        except OSError:
            pass
    return fresh


def reindex():
    """Refresh the BM25 cache, including removal of quarantined documents."""
    return _index()


def detach(project: Path, card_id: str) -> None:
    """Detach this project's auto-created card, preserving shared cards and backups."""
    slug = card_id.removeprefix("CARD:")
    if Path(slug).name != slug:
        raise RHError("invalid card id")
    path = cards_dir() / (slug + ".md")
    project = Path(project).resolve()
    with file_lock(home() / ".locks/cards.lock"):
        if path.is_file():
            meta, body = read_doc(path)
            projects = [x for x in as_list(meta.get("projects")) if x != str(project)]
            ours = str(project) in as_list(meta.get("projects"))
            if ours and not projects and (meta.get("source","").startswith("web ") or meta.get("source")=="lit add"):
                dest = home() / "quarantine" / path.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                i = 1
                while dest.exists():
                    i += 1
                    dest = dest.with_name("%s.v%d.md" % (slug, i))
                path.rename(dest)
            elif ours:
                meta["projects"] = projects
                write_doc(path,meta,body)
        links = project / "research/lit/cards.json"
        current = read_json(links,[]) or []
        kept = [r for r in current if r["id"]!="CARD:"+slug]
        if kept != current:
            write_json(links,kept)


def search(query: str, top: int = 10, tag: Optional[str] = None) -> List[Dict[str, Any]]:
    docs = _index()
    project = find_project(required=False)
    if project:
        from .lit.sources import norm_title
        lit = project / "research/lit"
        admitted = read_json(lit / "library.json", []) or []
        pending = read_json(lit / "inbox.json", []) or []
        rejected = read_json(lit / "rejected.json", []) or []
        # If another project keeps a fuller version, only search the exact
        # card linked under this project's retention decision.
        permitted = {norm_title(p["title"]): p.get("card") for p in admitted}
        permitted.update({norm_title(p["title"]): None for p in pending + rejected})
        docs = {slug: d for slug, d in docs.items()
                if permitted.get(norm_title(d["title"]), "CARD:" + slug) == "CARD:" + slug}
    if tag:
        docs = {k: v for k, v in docs.items() if tag in v.get("tags", []) + v.get("abstraction_tags", [])}
    q = tokenize(query)
    if not q or not docs:
        return []
    n = len(docs)
    avgdl = sum(sum(d["tf"].values()) for d in docs.values()) / max(n, 1)
    df: Counter = Counter()
    for d in docs.values():
        for t in set(q):
            if t in d["tf"]:
                df[t] += 1
    k1, b = 1.4, 0.75
    out = []
    for slug, d in docs.items():
        dl = sum(d["tf"].values()) or 1
        s = 0.0
        for t in q:
            f = d["tf"].get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avgdl))
        if s > 0:
            out.append({"id": "CARD:%s" % slug, "slug": slug, "score": round(s, 3), "title": d.get("title"),
                        "year": d.get("year"), "venue": d.get("venue"), "status": d.get("status"),
                        "verified": d.get("verified"), "abstraction_tags": d.get("abstraction_tags")})
    out.sort(key=lambda x: -x["score"])
    return out[:top]


def dedupe(threshold: float = 0.92) -> List[Dict[str, Any]]:
    from .lit.sources import norm_arxiv, norm_doi, norm_title

    cards = all_cards()
    pairs = []
    for i in range(len(cards)):
        for j in range(i + 1, len(cards)):
            a, b = cards[i][0], cards[j][0]
            why = None
            if a.get("doi") and norm_doi(a.get("doi")) == norm_doi(b.get("doi")):
                why = "same DOI"
            elif a.get("arxiv_id") and norm_arxiv(a.get("arxiv_id")) == norm_arxiv(b.get("arxiv_id")):
                why = "same arXiv id"
            else:
                r = difflib.SequenceMatcher(None, norm_title(a.get("title")), norm_title(b.get("title"))).ratio()
                if r >= threshold:
                    why = "title similarity %.2f" % r
            if why:
                pairs.append({"a": cards[i][2].stem, "b": cards[j][2].stem, "why": why})
    return pairs


def link(slug: str, project: Path, why: Optional[str]) -> Dict[str, Any]:
    p = card_path(slug)
    meta, body = read_doc(p)
    name = str(Path(project).resolve())
    projects = as_list(meta.get("projects"))
    if name not in projects:
        projects.append(name)
    meta["projects"] = projects
    write_doc(p, meta, body)
    f = Path(project) / "research" / "lit" / "cards.json"
    links = read_json(f, []) or []
    if not any(l.get("id") == meta["id"] for l in links):
        links.append({"id": meta["id"], "title": meta.get("title"), "why": why or "", "linked": now_iso()})
        write_json(f, links)
    return {"id": meta["id"], "project": name}


def from_lit(project: Path, ref: str) -> Dict[str, Any]:
    from .lit import search as SR

    m = re.match(r"^(L\d{3})[:#](\d+)$", ref)
    if not m:
        raise RHError("--from expects L001:3")
    papers = {p["n"]: p for p in SR.load_results(project, m.group(1))}
    n = int(m.group(2))
    if n not in papers:
        raise RHError("%s has no result #%d" % (m.group(1), n))
    return papers[n]


# ─── CLI ───────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh cards", description="跨课题方法卡片库（%s）" % home())
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="新建卡片（自动查重）")
    a.add_argument("--title")
    a.add_argument("--from", dest="from_ref", help="从检索结果建卡：L001:3")
    a.add_argument("--authors", default="")
    a.add_argument("--year", type=int)
    a.add_argument("--venue")
    a.add_argument("--doi")
    a.add_argument("--arxiv")
    a.add_argument("--url")
    a.add_argument("--code-url")
    a.add_argument("--tags", default="")
    a.add_argument("--abstraction-tags", default="")
    a.add_argument("--verify", action="store_true", help="建卡前核验论文存在性")
    a.add_argument("--force", action="store_true")
    a.add_argument("--link", action="store_true", help="同时关联到当前课题")
    a.add_argument("--project")
    for key, label, _ in SECTIONS:
        a.add_argument("--%s" % key, help=label)
    f = sub.add_parser("fill", help="填写/修改卡片字段")
    f.add_argument("slug")
    for key, label, _ in SECTIONS:
        f.add_argument("--%s" % key, help=label)
    f.add_argument("--code-url")
    f.add_argument("--repro-score", type=int, choices=range(0, 6))
    f.add_argument("--tags")
    f.add_argument("--abstraction-tags")
    s = sub.add_parser("search", help="BM25 检索卡片")
    s.add_argument("query")
    s.add_argument("--top", type=int, default=10)
    s.add_argument("--tag")
    s.add_argument("--json", action="store_true")
    sh = sub.add_parser("show")
    sh.add_argument("slug")
    ls = sub.add_parser("list")
    ls.add_argument("--status", choices=["draft", "complete"])
    ls.add_argument("--json", action="store_true")
    lk = sub.add_parser("link", help="把卡片关联到当前课题 research/lit/cards.json")
    lk.add_argument("slug")
    lk.add_argument("--why")
    lk.add_argument("--project")
    dd = sub.add_parser("dedupe", help="查找重复卡片")
    dd.add_argument("--threshold", type=float, default=0.92)
    vf = sub.add_parser("verify", help="核验卡片对应论文是否真实存在")
    vf.add_argument("slug", nargs="?")
    vf.add_argument("--all", action="store_true")
    sub.add_parser("lint", help="列出未填完/未核验的卡片")
    sub.add_parser("reindex", help="重建检索索引")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _main(args)
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


def _main(args: argparse.Namespace) -> int:
    if args.cmd == "add":
        src = None
        info: Dict[str, Any] = {}
        if args.from_ref:
            proj = find_project(Path(args.project) if args.project else None)
            info = from_lit(proj, args.from_ref)
            src = args.from_ref
        title = args.title or info.get("title")
        authors = as_list(args.authors) or info.get("authors") or []
        doi, arxiv_id = args.doi or info.get("doi"), args.arxiv or info.get("arxiv_id")
        year, venue = args.year or info.get("year"), args.venue or info.get("venue")
        project = find_project(Path(args.project) if args.project else None, required=False)
        if project:
            from .lit import library
            from .lit.sources import norm_arxiv, norm_doi
            hub = library.hub(project)
            managed = hub["inbox"] + hub["rejected"] + [p for group in hub["library"].values() for p in group]
            by_key = {paper["key"]: paper for paper in managed}
            identity = {"title": title or "", "doi": norm_doi(doi), "arxiv_id": norm_arxiv(arxiv_id)}
            decision = by_key.get(library.locate(by_key, identity))
            if decision and not decision.get("card"):
                raise RHError("本课题的文献分级未准入方法卡，请先在看板调整保留档位")
            if decision and decision.get("card"):
                print("本课题已关联方法卡 %s" % decision["card"])
                return 0
        verified = "verified" if args.from_ref else "unknown"  # API search results are real by construction
        if args.verify and not args.from_ref:
            from .lit.verify import verify_one

            r = verify_one({"title": title, "doi": doi, "arxiv_id": arxiv_id, "year": year, "venue": venue})
            verified = r["status"]
            if r["status"] == "unverified":
                raise RHError("论文核验失败（%s）：不建卡。若确认存在，去掉 --verify 并人工核对。" % r.get("reason"))
        fields = {k: getattr(args, k) for k, _, _ in SECTIONS if getattr(args, k)}
        extra = {k: info.get(k) for k in ("top", "award", "ccf", "tier")} if info else {}
        slug, path, created = add(title, authors, year, venue, doi, arxiv_id, args.url or info.get("url"), args.code_url,
                                  as_list(args.tags), as_list(args.abstraction_tags), fields, src, verified, extra, args.force)
        print(("新建卡片 CARD:%s → %s" if created else "已存在重复卡片 CARD:%s（%s），未新建；用 rh cards fill 补充") % (slug, path))
        if args.link:
            proj = find_project(Path(args.project) if args.project else None)
            link(slug, proj, None)
            print("已关联到课题 %s" % proj)
        missing = completeness(read_doc(path)[1])
        if missing:
            print("待填写：%s（rh cards fill %s --pain ... ）" % (", ".join(missing), slug))
        return 0
    if args.cmd == "fill":
        updates = {k: getattr(args, k) for k, _, _ in SECTIONS if getattr(args, k)}
        mu: Dict[str, Any] = {"code_url": args.code_url, "repro_score": args.repro_score}
        if args.tags is not None:
            mu["tags"] = as_list(args.tags)
        if args.abstraction_tags is not None:
            mu["abstraction_tags"] = as_list(args.abstraction_tags)
        r = fill(args.slug, updates, mu)
        print("CARD:%s → %s%s" % (r["slug"], r["status"], ("（缺：%s）" % ", ".join(r["missing"])) if r["missing"] else ""))
        return 0
    if args.cmd == "search":
        hits = search(args.query, args.top, args.tag)
        if args.json:
            print(json.dumps(hits, ensure_ascii=False, indent=2))
        else:
            for h in hits:
                print("%6.2f  %s  %s (%s %s) [%s/%s]" % (h["score"], h["id"], h["title"], h.get("venue") or "-",
                                                        h.get("year") or "-", h.get("status"), h.get("verified")))
            if not hits:
                print("（无匹配卡片）")
        return 0
    if args.cmd == "show":
        print(card_path(args.slug).read_text(encoding="utf-8"))
        return 0
    if args.cmd == "list":
        rows = []
        for meta, body, p in all_cards():
            if args.status and meta.get("status") != args.status:
                continue
            rows.append({"id": meta.get("id"), "title": meta.get("title"), "year": meta.get("year"),
                         "status": meta.get("status"), "verified": meta.get("verified")})
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        for r in rows if not args.json else []:
            print("%s  %s (%s) [%s/%s]" % (r["id"], r["title"], r.get("year") or "-", r["status"], r["verified"]))
        return 0
    if args.cmd == "link":
        proj = find_project(Path(args.project) if args.project else None)
        r = link(args.slug, proj, args.why)
        print("%s 已关联到 %s" % (r["id"], r["project"]))
        return 0
    if args.cmd == "dedupe":
        pairs = dedupe(args.threshold)
        for pr in pairs:
            print("可能重复：%s ↔ %s（%s）" % (pr["a"], pr["b"], pr["why"]))
        print("共 %d 对" % len(pairs))
        return 0
    if args.cmd == "verify":
        from .lit.verify import verify_one

        targets = [p for _, _, p in all_cards()] if args.all else [card_path(args.slug or "")]
        bad = 0
        for p in targets:
            meta, body = read_doc(p)
            if args.all and meta.get("verified") == "verified":
                continue
            r = verify_one({"title": meta.get("title"), "doi": meta.get("doi"), "arxiv_id": meta.get("arxiv_id"),
                            "year": meta.get("year"), "venue": meta.get("venue")})
            meta["verified"] = r["status"]
            if r.get("warnings"):
                meta["verify_warnings"] = r["warnings"]
            write_doc(p, meta, body)
            bad += r["status"] == "unverified"
            print("%s → %s %s" % (meta.get("id"), r["status"], r.get("method") or r.get("reason") or ""))
        return 1 if bad else 0
    if args.cmd == "lint":
        n = 0
        for meta, body, p in all_cards():
            missing = completeness(body)
            if missing or meta.get("verified") not in ("verified",):
                n += 1
                print("%s：%s%s" % (meta.get("id"), ("缺 " + ", ".join(missing)) if missing else "字段完整",
                                    "；未核验" if meta.get("verified") != "verified" else ""))
        print("共 %d 张卡片需要处理" % n if n else "✅ 所有卡片完整且已核验")
        return 0
    if args.cmd == "reindex":
        path = home() / "index.json"
        if path.exists():
            path.unlink()
        print("索引了 %d 张卡片" % len(_index()))
        return 0
    return 2
