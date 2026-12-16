"""Three-route literature search with an auditable log, merge/dedupe, screening and coverage check.

Routes (why three: same-track search alone misses the papers that actually unlock an idea):
  same-track    the task + method keywords of our own field
  failure       the failure phenomenon we diagnosed (anchored on OBS-xxx), phrased by symptom
  cross-domain  a de-jargonized mathematical description of the problem (`--abstraction`), so that
                work from other fields that solved the *same structure* becomes findable
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..util import RHError, as_list, file_lock, next_id, now_iso, read_doc, rel, slugify, write_doc
from ..util import read_json
from . import sources as S
from . import venues

ROUTES = ("same-track", "failure", "cross-domain")


def lit_dir(project: Path) -> Path:
    return Path(project) / "research" / "lit"


def find_log(project: Path, log_id: str) -> Path:
    d = lit_dir(project)
    for p in sorted(d.glob("%s*" % log_id)) if d.is_dir() else []:
        if p.is_dir() and (p.name == log_id or p.name.startswith(log_id + "-")):
            return p
    raise RHError("literature log %s not found" % log_id)


def merge(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Merge per-source result lists into one ranked, deduplicated list."""
    merged: Dict[str, Dict[str, Any]] = {}
    alias: Dict[str, str] = {}
    for res in results:
        for pos, p in enumerate(res.get("papers") or []):
            keys = [k for k in ("doi:" + p["doi"] if p.get("doi") else None,
                                "arxiv:" + p["arxiv_id"] if p.get("arxiv_id") else None,
                                "title:" + S.norm_title(p.get("title"))[:120]) if k]
            hit = next((alias[k] for k in keys if k in alias), None)
            if hit is None:
                hit = S.paper_key(p)
                merged[hit] = dict(p, score=0.0, queries=[], sources=list(p.get("sources") or []))
            m = merged[hit]
            for k in keys:
                alias[k] = hit
            for f in ("doi", "arxiv_id", "openreview_id", "abstract", "year", "citations", "comment"):
                if not m.get(f) and p.get(f):
                    m[f] = p[f]
            # prefer a real venue over "arXiv"; OpenReview's decision string carries oral/spotlight
            if p.get("venue") and (not m.get("venue") or m["venue"] == "arXiv" or "openreview" in p.get("sources", [])):
                m["venue"] = p["venue"]
            if p.get("listed_in"):
                m["listed_in"] = p["listed_in"]
            for s in p.get("sources") or []:
                if s not in m["sources"]:
                    m["sources"].append(s)
            if res.get("query") and res["query"] not in m["queries"]:
                m["queries"].append(res["query"])
            m["score"] += 1.0 / (1 + pos)
    out = []
    for m in merged.values():
        cls = venues.classify(m.get("venue"), extra_text=m.get("comment") or "", listed_in=m.get("listed_in"))
        m.update({k: v for k, v in cls.items()})
        m["key"] = S.paper_key(m)
        m["score"] = round(m["score"] + 0.3 * (len(m["sources"]) - 1) + 0.2 * (len(m["queries"]) - 1)
                           + (0.15 if m["tier"] == "top" else 0) + (0.1 if m.get("award") else 0)
                           + 0.05 * math.log1p(m.get("citations") or 0), 3)
        out.append(m)
    out.sort(key=lambda x: -x["score"])
    for i, m in enumerate(out, 1):
        m["n"] = i
    return out


def _domain_terms(project: Path) -> List[str]:
    pm = Path(project) / "research" / "project.md"
    if not pm.is_file():
        return []
    meta, _ = read_doc(pm)
    words: List[str] = []
    for k in ("domain", "task"):
        for w in re.findall(r"[A-Za-z][A-Za-z\-]{3,}|[一-鿿]{2,}", str(meta.get(k) or "")):
            words.append(w.lower())
    for w in as_list(meta.get("jargon")):
        words.append(str(w).lower())
    return sorted(set(words))


def run_search(project: Path, route: str, queries: List[str], sources: Optional[List[str]] = None,
               limit: int = 20, year_from: Optional[int] = None, abstraction: Optional[str] = None,
               obs: Optional[List[str]] = None, title: Optional[str] = None, idea: Optional[str] = None) -> Dict[str, Any]:
    if route not in ROUTES:
        raise RHError("route must be one of %s" % ", ".join(ROUTES))
    queries = [q.strip() for q in queries if q and q.strip()]
    if not queries:
        raise RHError("at least one --query is required")
    warnings: List[str] = []
    if route == "cross-domain":
        if not abstraction or len(abstraction.strip()) < 10:
            raise RHError("cross-domain 路线必须给出 --abstraction：用不含本领域术语的数学/结构语言描述问题（≥10字）")
        jargon = _domain_terms(project)
        leaked = sorted({w for q in queries for w in jargon if w and w in q.lower()})
        if leaked:
            warnings.append("跨域查询仍含本领域术语 %s：请改写成结构/数学描述，否则搜不到别的领域" % ", ".join(leaked))
    if route == "failure" and not obs:
        warnings.append("failure 路线未关联 OBS：请用 --obs 指向诊断出的失败现象")
    srcs = [s for s in (sources or list(S.DEFAULT_SOURCES))]
    bad = [s for s in srcs if s not in S.SOURCES]
    if bad:
        raise RHError("unknown source(s): %s (choose from %s)" % (", ".join(bad), ", ".join(S.SOURCES)))
    results = []
    for q in queries:
        for s in srcs:
            results.append(S.search(s, q, limit=limit, year_from=year_from))
    papers = merge(results)
    rejected = read_json(lit_dir(project)/"rejected.json", []) or []
    blocked_titles = {S.norm_title(r["title"]) for r in rejected}
    blocked_ids = {r["key"] for r in rejected}
    papers = [p for p in papers if S.norm_title(p["title"]) not in blocked_titles and S.paper_key(p) not in blocked_ids]
    for n,p in enumerate(papers,1):
        p["n"]=n
    status: Dict[str, Dict[str, int]] = {}
    for r in results:
        st = status.setdefault(r["source"], {})
        st[r["status"]] = st.get(r["status"], 0) + 1
        if r["status"] in ("blocked", "rate_limited", "network_error", "error", "parse_error"):
            hint = {"s2": "（可设置 S2_API_KEY）", "openalex": "（可设置 OPENALEX_API_KEY）",
                    "dblp": "（DBLP 可能返回反爬页面，改用 openalex/s2）"}.get(r["source"], "")
            warnings.append("%s 对查询“%s”%s%s" % (r["source"], r["query"], r["status"], hint))
    d = lit_dir(project)
    d.mkdir(parents=True, exist_ok=True)
    with file_lock(Path(project) / ".research" / "locks" / "lit.lock"):
        lid = next_id(d, "L", 3)
        ld = d / ("%s-%s" % (lid, slugify(title or queries[0], 32)))
        ld.mkdir()
    with open(ld / "results.jsonl", "w", encoding="utf-8") as fh:
        for p in papers:
            fh.write(json.dumps(dict(p, route=route), ensure_ascii=False) + "\n")
    meta = {"id": lid, "title": title or queries[0], "route": route, "queries": queries,
            "abstraction": abstraction, "sources": srcs, "source_status": status, "year_from": year_from,
            "obs": as_list(obs), "idea": idea, "n_results": len(papers), "picked": [], "screened": False,
            "created": now_iso(), "author": os.environ.get("RH_AGENT", "human"), "warnings": warnings}
    write_doc(ld / "log.md", meta, render_log_body(meta, papers))
    return {"id": lid, "dir": rel(ld, project), "n_results": len(papers), "warnings": warnings,
            "source_status": status, "papers": papers}


def _flag(p: Dict[str, Any]) -> str:
    bits = []
    if p.get("top"):
        bits.append(p["top"])
    elif p.get("tier") and p["tier"] != "other":
        bits.append(p["tier"])
    if p.get("ccf"):
        bits.append(p["ccf"])
    if p.get("award"):
        bits.append("★" + p["award"])
    if p.get("claimed"):
        bits.append("自称:%s" % p["claimed"])
    return " ".join(bits)


def render_log_body(meta: Dict[str, Any], papers: List[Dict[str, Any]], top: int = 40) -> str:
    L = ["# 检索日志 %s：%s" % (meta["id"], meta["title"]), "",
         "- 路线：**%s**%s" % (meta["route"], ("｜抽象：%s" % meta["abstraction"]) if meta.get("abstraction") else ""),
         "- 查询：%s" % "；".join("`%s`" % q for q in meta["queries"]),
         "- 数据源：%s" % "，".join("%s(%s)" % (s, ",".join("%s×%d" % kv for kv in meta["source_status"].get(s, {}).items()))
                                    for s in meta["sources"]),
         "- 结果：%d 篇（去重后），完整数据见 `results.jsonl`" % len(papers)]
    for w in meta.get("warnings") or []:
        L.append("- ⚠️ %s" % w)
    L += ["", "## 结果（按综合得分）", "", "| # | 标题 | 年份 | 发表 | 标记 | 来源 |", "|---|---|---|---|---|---|"]
    for p in papers[:top]:
        title = (p.get("title") or "").replace("|", "/")
        link = p.get("url") or ""
        L.append("| %d | [%s](%s) | %s | %s | %s | %s |" % (p["n"], title[:110], link, p.get("year") or "",
                                                          (p.get("venue") or "")[:40].replace("|", "/"), _flag(p),
                                                          ",".join(p.get("sources") or [])))
    if len(papers) > top:
        L.append("\n（其余 %d 篇见 results.jsonl）" % (len(papers) - top))
    L += ["", "## 筛选记录", "",
          "<!-- 用 `rh lit pick %s <序号> --why \"...\"` 记录每篇入选理由；全部看完后 `rh lit pick %s --done`。 -->" % (meta["id"], meta["id"]),
          "", "## 结论", "", "- （这一轮检索告诉了我们什么？哪些方向已被做过？哪些跨域机制值得借鉴？）", ""]
    return "\n".join(L)


def load_results(project: Path, log_id: str) -> List[Dict[str, Any]]:
    ld = find_log(project, log_id)
    out = []
    with open(ld / "results.jsonl", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                out.append(json.loads(line))
    return out


def pick(project: Path, log_id: str, numbers: List[int], why: Optional[str], done: bool = False) -> Dict[str, Any]:
    ld = find_log(project, log_id)
    meta, body = read_doc(ld / "log.md")
    papers = {p["n"]: p for p in load_results(project, log_id)}
    picked = as_list(meta.get("picked"))
    lines = []
    for n in numbers:
        if n not in papers:
            raise RHError("%s has no result #%d" % (log_id, n))
        if not why or len(why.strip()) < 6:
            raise RHError("请用 --why 写明入选理由（≥6字：它解决了什么、和我们的痛点/假设有何关系）")
        if n not in picked:
            picked.append(n)
        p = papers[n]
        lines.append("- #%d %s（%s %s）— %s" % (n, p.get("title"), p.get("venue") or "", p.get("year") or "", why.strip()))
    meta["picked"] = picked
    if done:
        meta["screened"] = True
        meta["screened_at"] = now_iso()
    if lines:
        marker = "## 筛选记录"
        i = body.find(marker)
        if i >= 0:
            j = body.find("\n## ", i + len(marker))
            j = j if j >= 0 else len(body)
            body = body[:j].rstrip("\n") + "\n" + "\n".join(lines) + "\n\n" + body[j:].lstrip("\n")
        else:
            body += "\n## 筛选记录\n" + "\n".join(lines) + "\n"
    write_doc(ld / "log.md", meta, body)
    return {"id": log_id, "picked": picked, "screened": meta["screened"]}


def list_logs(project: Path) -> List[Dict[str, Any]]:
    d = lit_dir(project)
    out = []
    if not d.is_dir():
        return out
    for ld in sorted(p for p in d.iterdir() if p.is_dir() and re.match(r"^L\d{3}", p.name)):
        if (ld / "log.md").is_file():
            meta, _ = read_doc(ld / "log.md")
            meta["_dir"] = rel(ld, project)
            out.append(meta)
    return out


def coverage(project: Path, idea: Optional[str] = None):
    """Coverage gate against lazy searching. Returns a gates.Report."""
    from ..gates import FAIL, PASS, WARN, Report

    r = Report("lit-coverage" + (":%s" % idea if idea else ""))
    logs = list_logs(project)
    if idea:
        scoped = [l for l in logs if l.get("idea") in (idea, None)]
        logs = scoped or logs
    if not logs:
        r.add(FAIL, "没有任何检索日志：先运行 rh lit search（三条路线）")
        return r
    by_route: Dict[str, List[Dict[str, Any]]] = {k: [] for k in ROUTES}
    for l in logs:
        by_route.setdefault(l.get("route"), []).append(l)
    for route, label in (("same-track", "同赛道"), ("failure", "失败现象"), ("cross-domain", "跨域抽象")):
        n = len(by_route.get(route) or [])
        r.ok(n > 0, "%s路线：%d 次检索" % (label, n), "缺少%s路线检索（--route %s）" % (label, route))
    queries = {q for l in logs for q in as_list(l.get("queries"))}
    r.ok(len(queries) >= 3, "共 %d 个不同查询" % len(queries), "查询太少（%d < 3）：换说法、换粒度再搜" % len(queries), WARN)
    abstractions = {str(l.get("abstraction")).strip() for l in by_route.get("cross-domain") or [] if l.get("abstraction")}
    if by_route.get("cross-domain"):
        r.ok(len(abstractions) >= 2, "跨域抽象 %d 种" % len(abstractions),
             "跨域只用了 %d 种抽象：至少再换一种数学/结构视角" % len(abstractions), WARN)
    ok_sources = {s for l in logs for s, st in (l.get("source_status") or {}).items() if (st or {}).get("ok")}
    r.ok(len(ok_sources) >= 2, "有效数据源：%s" % ", ".join(sorted(ok_sources)),
         "有效数据源不足 2 个（%s）：单一来源覆盖不全" % ", ".join(sorted(ok_sources)) or "无")
    unscreened = [l["id"] for l in logs if not l.get("screened") and not l.get("picked")]
    if unscreened:
        r.add(WARN, "检索了但没筛选：%s（rh lit pick）" % ", ".join(unscreened))
    if all(i["level"] == PASS for i in r.items):
        r.add(PASS, "检索覆盖达标")
    return r
