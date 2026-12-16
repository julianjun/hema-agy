"""`rh lit ...` — literature search / screening / coverage / verification."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..util import RHError, as_list, find_project, write_json
from . import search as SR
from . import sources as S
from . import verify as V


def parse_bib(text: str) -> List[Dict[str, Any]]:
    """Minimal BibTeX reader (title/year/doi/eprint/venue) for `rh lit verify --input refs.bib`."""
    out = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", text, re.S):
        body = m.group(3)
        fields: Dict[str, str] = {}
        for f in re.finditer(r"(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\"[^\"]*\"|\d+)", body):
            v = f.group(2).strip()
            if v[:1] in "{\"":
                v = v[1:-1]
            fields[f.group(1).lower()] = re.sub(r"[{}]", "", re.sub(r"\s+", " ", v)).strip()
        if m.group(1).lower() in ("string", "comment", "preamble"):
            continue
        out.append({"id": m.group(2), "title": fields.get("title"), "year": int(fields["year"]) if fields.get("year", "").isdigit() else None,
                    "doi": fields.get("doi"),
                    "arxiv_id": fields.get("eprint") if "arxiv" in (fields.get("archiveprefix", "") + fields.get("journal", "")).lower() or re.match(r"^\d{4}\.\d{4,5}", fields.get("eprint", "")) else None,
                    "venue": fields.get("booktitle") or fields.get("journal")})
    return out


def _load_inputs(path: str) -> List[Dict[str, Any]]:
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    if path.endswith(".bib") or text.lstrip().startswith("@"):
        return parse_bib(text)
    stripped = text.strip()
    if stripped.startswith("[") or stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            return data.get("papers", []) if isinstance(data, dict) else data
        except ValueError:
            pass
    return [json.loads(l) for l in text.splitlines() if l.strip()]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh lit", description="三路线文献检索、筛选、覆盖检查与引用核验")
    p.add_argument("--project")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="检索并写入 research/lit/L00x-*/")
    s.add_argument("--route", required=True, choices=SR.ROUTES)
    s.add_argument("--query", "-q", action="append", required=True)
    s.add_argument("--abstraction", help="cross-domain 必填：不含领域术语的数学/结构描述")
    s.add_argument("--sources", default=",".join(S.DEFAULT_SOURCES), help="逗号分隔：%s" % ",".join(S.SOURCES))
    s.add_argument("--limit", type=int, default=20)
    s.add_argument("--since", type=int, help="起始年份")
    s.add_argument("--obs", action="append", default=[])
    s.add_argument("--idea")
    s.add_argument("--title")
    s.add_argument("--json", action="store_true")
    sub.add_parser("list", help="列出检索日志").add_argument("--json", action="store_true")
    sh = sub.add_parser("show", help="查看某次检索的结果")
    sh.add_argument("id")
    sh.add_argument("--top", type=int, default=20)
    sh.add_argument("--json", action="store_true")
    pk = sub.add_parser("pick", help="记录入选论文及理由")
    pk.add_argument("id")
    pk.add_argument("numbers", nargs="*", type=int)
    pk.add_argument("--why")
    pk.add_argument("--done", action="store_true", help="标记本日志已筛选完")
    ck = sub.add_parser("check", help="检索覆盖检查（防偷懒）")
    ck.add_argument("--idea")
    ck.add_argument("--json", action="store_true")
    v = sub.add_parser("verify", help="核验引用是否真实存在")
    v.add_argument("--input", help=".json/.jsonl/.bib 文件，- 表示 stdin")
    v.add_argument("--title")
    v.add_argument("--doi")
    v.add_argument("--arxiv")
    v.add_argument("--venue")
    v.add_argument("--year", type=int)
    v.add_argument("--out")
    v.add_argument("--no-cache", action="store_true")
    v.add_argument("--json", action="store_true")
    return p


def _print_papers(papers: List[Dict[str, Any]], top: int) -> None:
    for x in papers[:top]:
        print("%3d. %s (%s, %s) [%s] %s" % (x["n"], x.get("title"), x.get("venue") or "-", x.get("year") or "-",
                                            SR._flag(x) or x.get("tier", ""), x.get("url") or ""))


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "verify":
            return _verify(args)
        project = find_project(Path(args.project) if args.project else None)
        if args.cmd == "search":
            res = SR.run_search(project, args.route, args.query, [s.strip() for s in args.sources.split(",") if s.strip()],
                                args.limit, args.since, args.abstraction, args.obs, args.title, args.idea)
            if args.json:
                print(json.dumps({k: v for k, v in res.items() if k != "papers"}, ensure_ascii=False, indent=2))
            else:
                print("%s → %s（%d 篇）" % (res["id"], res["dir"], res["n_results"]))
                for w in res["warnings"]:
                    print("⚠️  %s" % w)
                _print_papers(res["papers"], 15)
                print("\n下一步：逐篇判断，`rh lit pick %s <序号> --why \"...\"`，看完 `--done`。" % res["id"])
            return 0
        if args.cmd == "list":
            logs = SR.list_logs(project)
            if args.json:
                print(json.dumps(logs, ensure_ascii=False, indent=2))
            for l in logs if not args.json else []:
                print("%s [%s] %s｜%d 篇｜入选 %d%s" % (l["id"], l.get("route"), l.get("title"), l.get("n_results", 0),
                                                   len(as_list(l.get("picked"))), "｜已筛完" if l.get("screened") else ""))
            return 0
        if args.cmd == "show":
            papers = SR.load_results(project, args.id)
            if args.json:
                print(json.dumps(papers[:args.top], ensure_ascii=False, indent=2))
            else:
                _print_papers(papers, args.top)
            return 0
        if args.cmd == "pick":
            r = SR.pick(project, args.id, args.numbers, args.why, args.done)
            print("%s 入选：%s%s" % (r["id"], ", ".join("#%d" % n for n in r["picked"]) or "无", "（已筛完）" if r["screened"] else ""))
            return 0
        if args.cmd == "check":
            from ..gates import render

            rep = SR.coverage(project, args.idea)
            print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2) if args.json else render(rep))
            return 0 if rep.passed else 1
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 2


def _verify(args: argparse.Namespace) -> int:
    if args.input:
        papers = _load_inputs(args.input)
    else:
        if not (args.title or args.doi or args.arxiv):
            raise RHError("give --input or one of --title/--doi/--arxiv")
        papers = [{"title": args.title, "doi": args.doi, "arxiv_id": args.arxiv, "venue": args.venue, "year": args.year}]
    rep = V.verify_many(papers, use_cache=not args.no_cache)
    if args.out:
        write_json(Path(args.out), rep)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        icon = {"verified": "✅", "unverified": "❌", "verify_pending": "⏳"}
        for r in rep["papers"]:
            inp = r["input"]
            label = inp.get("title") or inp.get("doi") or inp.get("arxiv_id")
            extra = r.get("method") or r.get("reason") or ""
            print("%s %s — %s%s" % (icon.get(r["status"], "?"), label, extra,
                                    ("；" + "；".join(r["warnings"])) if r.get("warnings") else ""))
        print("结论：%s（verified %d / unverified %d / pending %d）" % (rep["verdict"], rep["verified"], rep["unverified"],
                                                                 rep["verify_pending"]))
        if rep["verify_pending"]:
            print("⏳ pending 表示网络/限流/被拒，不代表论文不存在；稍后重试或人工核对。")
    return 1 if rep["verdict"] == "BLOCKED" else 0
