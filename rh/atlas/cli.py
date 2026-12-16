"""`rh atlas` — top-venue honored-paper library: build once, search across fields, grow with notes."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..util import RHError, find_project
from . import harvest as H
from .store import DEFAULT_VENUES, DEFAULT_YEARS, HONORED, TIER_RANK, Atlas, norm_venue

PLAN = {
    "CVPR": "paperlists（Poster/Highlight，部分年份缺 Oral/Award）+ honors 任务包补 Oral/Best Paper",
    "ICCV": "paperlists + honors 任务包补 Oral/Award",
    "ECCV": "paperlists + honors 任务包补 Oral/Award",
    "NeurIPS": "openreview（oral/spotlight/poster）或 paperlists + honors 任务包补 Outstanding Paper",
    "ICLR": "openreview（oral/spotlight/poster）或 paperlists + honors 任务包补 Outstanding Paper",
    "ICML": "openreview / paperlists（oral/spotlight）+ honors 任务包补 Outstanding Paper",
    "AAAI": "paperlists（检查是否带 Oral）+ honors 任务包补 Outstanding/Distinguished Paper",
    "IJCAI": "paperlists + honors 任务包补 Distinguished Paper",
    "ACM-MM": "paperlists（只有部分年份）/ dblp 底表 + honors 任务包补 Oral/Best Paper",
    "MICCAI": "miccai 官方开放获取索引（全量底表）+ honors 任务包补 Oral/Best Paper/Young Scientist",
}


def _years(s: Optional[str]) -> List[int]:
    if not s:
        return list(DEFAULT_YEARS)
    out: List[int] = []
    for part in str(s).replace("–", "-").split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            out += list(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def _tiers(s: Optional[str]) -> Optional[List[str]]:
    if not s:
        return None
    if s.endswith("+"):
        base = TIER_RANK.get(s[:-1], 0)
        return [t for t, r in TIER_RANK.items() if r >= base and r > 0]
    return [x.strip() for x in s.split(",") if x.strip()]


def _who() -> str:
    return os.environ.get("RH_AGENT") or "human"


def _fmt_hit(i: int, d: Dict[str, Any]) -> str:
    L = ["%2d. [%s %s · %s] %s  (atlas:%s%s)" % (i, d["venue"], d["year"], d["tier"], d["title"], d["id"],
                                                 (" ★%.1f" % d["rating"]) if d.get("rating") else "")]
    if d.get("domains") or d.get("mechanisms"):
        L.append("    领域=%s · 机制=%s" % (d.get("domains") or "-", d.get("mechanisms") or "-"))
    dg = d.get("digest")
    if dg:
        for k, lab in (("problem", "问题"), ("mechanism", "机制"), ("transferable", "可借鉴")):
            if dg.get(k):
                L.append("    %s：%s" % (lab, dg[k][:200]))
    elif d.get("abstract"):
        L.append("    摘要：%s…" % d["abstract"][:220].replace("\n", " "))
    for n in d.get("notes") or []:
        L.append("    笔记[%s]：%s" % (n.get("by"), (n.get("text") or "")[:160]))
    return "\n".join(L)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh atlas", description="顶会荣誉论文资产库（~/.research-atlas/atlas.db；不存 PDF）")
    p.add_argument("--db", help="atlas.db 路径（默认 $RH_ATLAS_HOME/atlas.db）")
    s = p.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("borrow", help="从痛点出发，分路检索已筛选论文并可生成网页提示词")
    b.add_argument("--brief", required=True, help="公开问题说明 JSON，见 venue-atlas")
    b.add_argument("--top", type=int, default=9)
    b.add_argument("--web", action="store_true", help="同步生成待手递的顶会顶刊检索包")
    b.add_argument("--lexical", action="store_true", help="只用标题摘要 BM25")
    b.add_argument("--json", action="store_true")
    idx = s.add_parser("borrow-index", help="只读 methods_core，生成可重建的 CPU 语义索引")
    idx.add_argument("--threads", type=int, default=8)
    st = s.add_parser("status", help="覆盖矩阵：会议 × 年份 × 荣誉档位")
    st.add_argument("--venue", action="append")
    st.add_argument("--years")
    st.add_argument("--json", action="store_true")
    s.add_parser("plan", help="全覆盖采集计划（给 Codex 照着执行）")
    pl = s.add_parser("import-paperlists", help="导入 papercopilot/paperlists 克隆目录")
    pl.add_argument("dir")
    pl.add_argument("--venue", action="append")
    pl.add_argument("--years")
    pl.add_argument("--honored-only", action="store_true", help="只要 Oral/Spotlight/Highlight/Award")
    im = s.add_parser("import", help="导入 CSV/TSV/JSON/JSONL（官方获奖页整理、GPT-web 荣誉清单等）")
    im.add_argument("file")
    im.add_argument("--venue")
    im.add_argument("--year", type=int)
    im.add_argument("--tier")
    im.add_argument("--source", default="manual")
    hv = s.add_parser("harvest", help="在线采集：openreview | dblp | miccai")
    hv.add_argument("source", choices=["openreview", "dblp", "miccai"])
    hv.add_argument("--venue", default="MICCAI")
    hv.add_argument("--year", type=int, required=True)
    hv.add_argument("--venueid")
    hv.add_argument("--toc", action="append")
    en = s.add_parser("enrich", help="用 OpenAlex 按标题补摘要（荣誉论文优先）")
    en.add_argument("--limit", type=int, default=200)
    en.add_argument("--tier")
    for name in ("search", "transfer"):
        q = s.add_parser(name, help="检索（transfer 默认只看荣誉，排除领域请传 --not-domain）")
        if name == "search":
            q.add_argument("query")
        else:
            q.add_argument("--abstraction", required=True, help="去术语化的问题描述（英文效果最好）")
        q.add_argument("--venue", action="append")
        q.add_argument("--years")
        q.add_argument("--tier", help="如 oral,award 或 spotlight+（含以上）")
        q.add_argument("--domain")
        q.add_argument("--not-domain")
        q.add_argument("--mechanism")
        q.add_argument("--top", type=int, default=12)
        q.add_argument("--json", action="store_true")
    g = s.add_parser("gaps", help="别的领域荣誉论文常用、本领域罕见的机制（借鉴候选）")
    g.add_argument("--domain", required=True)
    g.add_argument("--min-tier", default="spotlight")
    g.add_argument("--years")
    g.add_argument("--top", type=int, default=15)
    g.add_argument("--json", action="store_true")
    sh = s.add_parser("show")
    sh.add_argument("ref")
    sh.add_argument("--json", action="store_true")
    nt = s.add_parser("note", help="给论文写笔记/打分（越用越好用）")
    nt.add_argument("ref")
    nt.add_argument("text")
    nt.add_argument("--rating", type=int)
    dg = s.add_parser("digest", help="去术语化摘要：add | export | import | packet")
    ds = dg.add_subparsers(dest="dcmd", required=True)
    da = ds.add_parser("add")
    da.add_argument("ref")
    for f in ("problem", "mechanism", "transferable", "assumption", "domain"):
        da.add_argument("--" + f, default="")
    for name in ("export", "packet"):
        de = ds.add_parser(name)
        de.add_argument("--n", type=int, default=120)
        de.add_argument("--tier")
        de.add_argument("--domain")
        de.add_argument("--not-domain")
        de.add_argument("--venue", action="append")
        if name == "export":
            de.add_argument("--out", required=True)
    di = ds.add_parser("import")
    di.add_argument("file")
    di.add_argument("--by", default=None)
    cd = s.add_parser("card", help="把资产库论文变成方法卡片并关联当前课题")
    cd.add_argument("ref")
    cd.add_argument("--why", default="")
    s.add_parser("retag", help="词表更新后重新打领域/机制标签")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    a = build_parser().parse_args(argv)
    try:
        if a.cmd == "plan":
            print("# 资产库全覆盖采集计划（默认 10 个会议 × %d–%d）\n" % (DEFAULT_YEARS[0], DEFAULT_YEARS[-1]))
            for v in DEFAULT_VENUES:
                print("- %-8s %s" % (v, PLAN[v]))
            print("\n详细步骤见仓库 docs/ATLAS_PLAYBOOK.md；每一步之后跑 `rh atlas status` 看缺口。")
            return 0
        if a.cmd in ("borrow-index", "borrow"):
            from . import borrow
            path = Path(a.db) if a.db else borrow.home() / "atlas.db"
            if not path.is_file():
                raise RHError("未找到资产库 " + str(path))
            with Atlas(path, read_only=True) as at:
                if a.cmd == "borrow-index":
                    print(json.dumps(borrow.build_index(at, a.threads), ensure_ascii=False))
                    return 0
                return borrow.run(at, a)
        with Atlas(Path(a.db) if a.db else None) as at:
            return _run(at, a)
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


def _run(at: Atlas, a: argparse.Namespace) -> int:
    if a.cmd == "status":
        cov = at.coverage(a.venue, _years(a.years))
        if a.json:
            print(json.dumps(cov, ensure_ascii=False, indent=2))
            return 0
        print("资产库：%s（%d 篇；全文检索：%s）" % (cov["db"], cov["total"], "FTS5" if cov["fts"] else "Python BM25"))
        years = cov["years"]
        print("\n%-8s " % "会议" + " ".join("%-22s" % y for y in years))
        for v in cov["venues"]:
            cells = []
            for y in years:
                c = cov["cells"]["%s %d" % (v, y)]
                t = c["tiers"]
                if not c["total"]:
                    cells.append("%-22s" % ("— 非会年" if c["off_year"] else "· 空"))
                    continue
                txt = "A%d O%d S%d H%d 全%d" % (t.get("award", 0), t.get("oral", 0), t.get("spotlight", 0),
                                                t.get("highlight", 0), c["total"])
                cells.append("%-22s" % (("⚠ " if c["missing"] else "· ") + txt))
            print("%-8s " % v + " ".join(cells))
        print("\nA=Award O=Oral S=Spotlight H=Highlight 全=含普通接收。⚠ 提醒核对年份及官方档位，有记录不代表已收齐。")
        gaps = [k for k, c in cov["cells"].items() if c["missing"]]
        if gaps:
            print("待核对 " + "，".join(gaps[:30]) + (" …" if len(gaps) > 30 else ""))
        return 0
    if a.cmd == "import-paperlists":
        venues = a.venue or DEFAULT_VENUES
        total: Dict[str, int] = {"added": 0, "updated": 0, "skipped": 0}
        found = 0
        for v, y, path in H.paperlists_files(Path(a.dir), venues, _years(a.years)):
            found += 1
            r = at.import_rows(H.parse_paperlists(path, v, y, a.honored_only), "paperlists", note=str(path.name))
            print("%s %d：+%d 更新%d 跳过%d" % (v, y, r["added"], r["updated"], r["skipped"]))
            for k in total:
                total[k] += r[k]
        if not found:
            raise RHError("在 %s 下没有找到 <venue>/<venue><year>.json（先 git clone papercopilot/paperlists）" % a.dir)
        print("合计：%s" % total)
        return 0
    if a.cmd == "import":
        rows = H.read_table(Path(a.file), a.venue, a.year, a.tier)
        print(json.dumps(at.import_rows(rows, a.source, note=Path(a.file).name), ensure_ascii=False))
        return 0
    if a.cmd == "harvest":
        if a.source == "openreview":
            rows, info = H.openreview(a.venue, a.year, a.venueid)
        elif a.source == "dblp":
            rows, info = H.dblp(a.venue, a.year, a.toc)
        else:
            rows, info = H.miccai(a.year)
        r = at.import_rows(rows, a.source)
        print("%s %s %d：取回 %d 行 → %s；%s" % (a.source, norm_venue(a.venue) if a.source != "miccai" else "MICCAI", a.year,
                                         len(rows), r, json.dumps(info, ensure_ascii=False)))
        return 0 if rows else 1
    if a.cmd == "enrich":
        n_ok = 0
        rows = at.missing_abstracts(a.limit, _tiers(a.tier))
        for row in rows:
            got = H.openalex_abstract(row["title"], row["year"])
            if got and got.get("abstract"):
                at.set_abstract(int(row["id"]), got["abstract"], {"doi": got.get("doi")})
                n_ok += 1
        print("补摘要：%d / %d" % (n_ok, len(rows)))
        return 0
    if a.cmd in ("search", "transfer"):
        if a.cmd == "transfer":
            hits = at.search(a.abstraction, a.venue, _years(a.years) if a.years else None,
                             _tiers(a.tier) or list(HONORED), a.domain, a.not_domain, a.mechanism, a.top)
        else:
            hits = at.search(a.query, a.venue, _years(a.years) if a.years else None, _tiers(a.tier), a.domain,
                             a.not_domain, a.mechanism, a.top)
        if a.json:
            print(json.dumps(hits, ensure_ascii=False, indent=2, default=str))
        else:
            for i, d in enumerate(hits, 1):
                print(_fmt_hit(i, d))
            if not hits:
                print("（无结果：换英文关键词、去掉过滤条件，或先 `rh atlas status` 看库里有没有数据）")
        return 0
    if a.cmd == "gaps":
        g = at.gaps(a.domain, a.min_tier, _years(a.years) if a.years else None, top=a.top)
        if a.json:
            print(json.dumps(g, ensure_ascii=False, indent=2))
            return 0
        print("领域 %s：库内 %d 篇 vs 其他领域 %d 篇（荣誉档 ≥ %s）" % (g["domain"], g["n_in"], g["n_out"], a.min_tier))
        print("别处常用、本领域罕见的机制（借鉴候选；lift=别处占比/本领域占比，trend>1 表示近两年在升温）：")
        for c in g["candidates"]:
            print("- %-22s 别处 %4.1f%%（%d 篇） 本领域 %4.1f%%（%d 篇） lift=%s trend=%s" % (
                c["mechanism"], 100 * c["share_out"], c["n_out"], 100 * c["share_in"], c["n_in"], c["lift"], c["trend"]))
            for e in c["examples"][:3]:
                print("    例：[%s %s %s] %s (atlas:%s)" % (e["venue"], e["year"], e["tier"], e["title"], e["id"]))
        return 0
    if a.cmd == "show":
        d = at.paper(a.ref)
        if a.json:
            print(json.dumps(d, ensure_ascii=False, indent=2, default=str))
            return 0
        print("[%s %s · %s] %s (atlas:%s)\n作者：%s\n链接：%s\n代码：%s\n领域：%s 机制：%s\n来源：%s\n\n%s" % (
            d["venue"], d["year"], d["tier"], d["title"], d["id"], d.get("authors") or "-", d.get("url") or d.get("pdf") or "-",
            d.get("code") or "-", d.get("domains") or "-", d.get("mechanisms") or "-", d.get("sources"), d.get("abstract") or "（无摘要）"))
        for x in d["digests"]:
            print("\n摘要卡（%s）：问题=%s\n  机制=%s\n  可借鉴=%s" % (x["by"], x["problem"], x["mechanism"], x["transferable"]))
        for x in d["notes"]:
            print("\n笔记（%s %s）：%s" % (x["by"], ("★%s" % x["rating"]) if x["rating"] else "", x["text"]))
        return 0
    if a.cmd == "note":
        proj = ""
        try:
            proj = str(find_project())
        except RHError:
            pass
        pid = at.add_note(a.ref, a.text, a.rating, _who(), proj)
        print("已记录到 atlas:%d（检索时会参考你的打分和笔记）" % pid)
        return 0
    if a.cmd == "digest":
        if a.dcmd == "add":
            pid = at.add_digest(a.ref, a.problem, a.mechanism, a.transferable, a.assumption, a.domain, by=_who())
            print("摘要已写入 atlas:%d" % pid)
            return 0
        if a.dcmd == "import":
            from ..webresearch import parse_reply

            text = Path(a.file).read_text(encoding="utf-8")
            rows = [json.loads(x) for x in text.splitlines() if x.strip().startswith("{")] if a.file.endswith(".jsonl") \
                else parse_reply(text)["rows"]
            print(json.dumps(at.import_digests(rows, by=a.by or _who()), ensure_ascii=False))
            return 0
        batch = at.digest_batch(a.n, _tiers(a.tier), a.domain, a.not_domain, a.venue)
        if not batch:
            print("没有缺摘要卡的论文（或它们还没有摘要：先 rh atlas enrich）")
            return 1
        if a.dcmd == "export":
            Path(a.out).write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in batch), encoding="utf-8")
            print("已导出 %d 篇到 %s；写好后 `rh atlas digest import <结果.jsonl>`" % (len(batch), a.out))
            return 0
        from .. import webresearch

        project = find_project()
        block = "```jsonl\n" + "".join(json.dumps(b, ensure_ascii=False) + "\n" for b in batch) + "```"
        r = webresearch.build(project, "digest", "资产库摘要批次（%d 篇）" % len(batch), [], extra=block)
        print("%s 已生成（%d 篇）→ %s；回复带回后 rh web save-reply / rh web ingest 即写入资产库" % (r["id"], len(batch), r["full"]))
        return 0
    if a.cmd == "card":
        from .. import cards

        d = at.paper(a.ref)
        dg = d["digests"][0] if d["digests"] else {}
        fields = {k2: "【资产库摘要，待读原文确认】" + str(dg[k1]) for k1, k2 in
                  (("problem", "pain"), ("mechanism", "mechanism"), ("transferable", "transferable"),
                   ("assumption", "assumption")) if dg.get(k1)}
        slug, path, created = cards.add(d["title"], [x.strip() for x in (d.get("authors") or "").split(",") if x.strip()],
                                        d["year"], "%s %s" % (d["venue"], d["year"]), d.get("doi"), d.get("arxiv_id"),
                                        d.get("url"), d.get("code"), [d["tier"]], (d.get("mechanisms") or "").split(","),
                                        fields, "atlas:%s" % d["id"], "verified", {"honor": d["tier"]})
        try:
            cards.link(slug, find_project(), a.why or "atlas:%s" % d["id"])
        except RHError:
            pass
        print("%s CARD:%s → %s" % ("已创建" if created else "已存在", slug, path))
        return 0
    if a.cmd == "retag":
        print("重新打标签：%d 篇" % at.retag())
        return 0
    raise RHError("unknown atlas command")
