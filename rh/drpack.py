"""Deep-research pack: a brief for an external deep-research tool, and verified ingestion of its report.

build  → research/lit/deep_research/DR-00x-<slug>/DEEP_RESEARCH_BRIEF.md (paste into ChatGPT / Gemini
         Deep Research). It carries our diagnosed failures and hypotheses, the papers we already
         know, the three-route mandate, and a machine-readable output contract.
ingest → extracts the ```jsonl paper list from the returned report, verifies every citation, drafts
         method cards only for verified papers and lists the rest in SUSPECTS.md.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import cards, records
from .util import RHError, as_list, file_lock, find_project, next_id, now_iso, read_doc, read_json, rel, slugify, write_json, atomic_write

FIELDS = ["title", "authors", "year", "venue", "doi", "arxiv_id", "url", "route", "why_relevant",
          "mechanism_abstraction", "assumption_challenged", "evidence", "confidence"]


def dr_root(project: Path) -> Path:
    return Path(project) / "research" / "lit" / "deep_research"


def find_pack(project: Path, pid: str) -> Path:
    d = dr_root(project)
    for p in sorted(d.glob("%s*" % pid)) if d.is_dir() else []:
        if p.is_dir() and (p.name == pid or p.name.startswith(pid + "-")):
            return p
    raise RHError("deep-research pack %s not found" % pid)


def _known_papers(project: Path, limit: int = 40) -> List[str]:
    from .lit import search as SR

    out: List[str] = []
    for log in SR.list_logs(project):
        picked = as_list(log.get("picked"))
        if not picked:
            continue
        try:
            res = {p["n"]: p for p in SR.load_results(project, log["id"])}
        except (RHError, OSError):
            continue
        for n in picked:
            if n in res:
                p = res[n]
                out.append("%s (%s %s)" % (p.get("title"), p.get("venue") or "", p.get("year") or ""))
    for c in read_json(Path(project) / "research" / "lit" / "cards.json", []) or []:
        out.append(str(c.get("title")))
    from .lit.sources import norm_title

    seen, uniq = set(), []
    for x in out:
        k = norm_title(x.split(" (")[0])
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq[:limit]


def build(project: Path, topic: str, obs: Optional[List[str]] = None, hyps: Optional[List[str]] = None,
          idea: Optional[str] = None, question: Optional[str] = None, since: int = 2019) -> Dict[str, Any]:
    project = Path(project)
    pm = project / "research" / "project.md"
    pmeta: Dict[str, Any] = read_doc(pm)[0] if pm.is_file() else {}
    obs_ids = list(obs or []) or [o["id"] for o in records.list_records(project, "obs") if o.get("systematic")][:6]
    hyp_ids = list(hyps or []) or [h["id"] for h in records.list_records(project, "hyp")
                                   if h.get("status") in ("open", "testing", "supported")][:6]
    L = ["# Deep Research Brief：%s" % topic, "",
         "> 这是给外部深度研究工具（ChatGPT / Gemini Deep Research 等）的完整指令。请整体粘贴使用。", "",
         "## 1. 你的任务",
         "为一个准备投稿 %s 的研究课题做系统性文献调研。目标不是罗列相关工作，而是找到**能解释我们观察到的失败、"
         "或能启发新机制**的论文——尤其是其他领域里解决过“同一种数学结构问题”的工作。" % "/".join(
             str(v) for v in as_list(pmeta.get("target_venues")) or ["顶会"]), ""]
    L += ["## 2. 课题背景",
          "- 课题：%s" % (pmeta.get("title") or topic),
          "- 任务：%s；领域：%s" % (pmeta.get("task") or "（未填）", pmeta.get("domain") or "（未填）"),
          "- 数据集：%s；指标：%s" % (", ".join(str(x) for x in as_list(pmeta.get("datasets"))) or "（未填）",
                                     ", ".join(str(x) for x in as_list(pmeta.get("metrics"))) or "（未填）")]
    for q in as_list(pmeta.get("research_questions")):
        L.append("- 研究问题：%s" % q)
    if question:
        L.append("- 本次重点问题：%s" % question)
    L += ["", "## 3. 我们已经诊断出的失败现象（来自真实实验）"]
    for oid in obs_ids:
        try:
            m, b, _ = records.load(project, oid)
            L.append("- **%s %s**：切片=%s，指标=%s，幅度=%s，涉及基线=%s" % (
                oid, m.get("title"), m.get("slice") or "-", m.get("metric") or "-", m.get("effect") or "-",
                ", ".join(str(x) for x in as_list(m.get("baselines"))) or "-"))
        except RHError:
            continue
    if not obs_ids:
        L.append("- （尚无系统性失败观察；请侧重同赛道强基线与其已知局限）")
    L += ["", "## 4. 当前假设"]
    for hid in hyp_ids:
        try:
            m, _, _ = records.load(project, hid)
            L.append("- **%s**（%s）：%s；挑战的隐含假设：%s" % (hid, m.get("status"), m.get("statement") or m.get("title"),
                                                         m.get("assumption_challenged") or "-"))
        except RHError:
            continue
    if idea:
        try:
            m, _, _ = records.load(project, idea)
            L += ["", "## 5. 候选 Idea（请重点找“完全等价的已发表工作”与“相近但关键不同的工作”）",
                  "- %s：%s" % (idea, m.get("title")),
                  "- 被打破的假设：%s" % (m.get("assumption") or "-"),
                  "- 核心机制：%s" % (m.get("mechanism") or "-"),
                  "- 去术语化抽象：%s" % (m.get("abstraction") or "-")]
        except RHError:
            pass
    known = _known_papers(project)
    L += ["", "## 6. 我们已经读过的论文（不要重复推荐，除非你要指出我们误读了它）"]
    L += ["- %s" % k for k in known] or ["- （暂无）"]
    L += ["", "## 7. 检索要求（三条路线都必须覆盖）",
          "1. **同赛道**：%s 起至今的强基线与 SOTA，标注 Oral / Spotlight / Best Paper；关注作者承认的局限与失败案例。" % since,
          "2. **失败现象路线**：直接以第 3 节的现象（而非方法名）为检索词，找分析过同类失败的论文，包括负面结果与分析型论文。",
          "3. **跨域抽象路线**：先把我们的问题改写成 2–3 种不含本领域术语的数学/结构描述（例如“在强噪声下估计稀疏小目标的支撑集”），"
          "再到信号处理、统计、物理、遥感、天文、机器人、优化、NLP 等领域找解决过同构问题的工作，并说明映射关系。",
          "4. 优先 CVPR/ICCV/ECCV/NeurIPS/ICML/ICLR/AAAI/MICCAI/TPAMI/TMI/MedIA 及 Nature 系列，但跨域路线不限 venue。",
          "", "## 8. 硬性规则",
          "- **绝不编造论文**。不确定 DOI/arXiv 号就留空，不要猜。每篇都要能被 arXiv / DOI / 标题检索到。",
          "- 区分【论文原文声称】与【你的推断】；`evidence` 字段写原文中支持你判断的句子或章节。",
          "- 若认为候选 Idea 已被完全做过，必须给出那篇论文并说明“完全等价”在哪里；仅“方向相近”不算。",
          "", "## 9. 输出格式",
          "先写一份中文分析报告（按三条路线组织，最后给出“对我们最有启发的 5 篇及原因”）。",
          "报告末尾必须附一个 ```jsonl 代码块，每行一篇论文，字段如下（未知字段用 null）：", "",
          "```jsonl",
          json.dumps({k: ("same-track|failure|cross-domain" if k == "route" else ("high|medium|low" if k == "confidence" else
                                                                                  ([] if k == "authors" else None)))
                      for k in FIELDS}, ensure_ascii=False),
          "```", ""]
    d = dr_root(project)
    d.mkdir(parents=True, exist_ok=True)
    with file_lock(project / ".research" / "locks" / "drpack.lock"):
        pid = next_id(d, "DR", 3, "-")
        pd = d / ("%s-%s" % (pid, slugify(topic, 32)))
        pd.mkdir()
    atomic_write(pd / "DEEP_RESEARCH_BRIEF.md", "\n".join(L))
    meta = {"id": pid, "topic": topic, "obs": obs_ids, "hyps": hyp_ids, "idea": idea, "created": now_iso(),
            "status": "brief_ready"}
    write_json(pd / "meta.json", meta)
    return {"id": pid, "dir": rel(pd, project), "brief": rel(pd / "DEEP_RESEARCH_BRIEF.md", project)}


def extract_papers(report: str) -> List[Dict[str, Any]]:
    papers: List[Dict[str, Any]] = []
    for block in re.findall(r"```(?:jsonl|json|ndjson)\s*\n(.*?)\n```", report, re.S):
        block = block.strip()
        if block.startswith("["):
            try:
                data = json.loads(block)
                papers += [p for p in data if isinstance(p, dict)]
                continue
            except ValueError:
                pass
        for line in block.splitlines():
            line = line.strip().rstrip(",")
            if not line.startswith("{"):
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if isinstance(obj, dict) and obj.get("title"):
                papers.append(obj)
    return [p for p in papers if str(p.get("title") or "").strip() and "|" not in str(p.get("route") or "")]


def ingest(project: Path, pid: str, report_path: Path, make_cards: bool = True) -> Dict[str, Any]:
    from .lit.verify import verify_many

    pd = find_pack(project, pid)
    text = Path(report_path).read_text(encoding="utf-8")
    if Path(report_path).resolve() != (pd / "report.md").resolve():
        shutil.copyfile(str(report_path), str(pd / "report.md"))
    papers = extract_papers(text)
    if not papers:
        raise RHError("报告中没有找到 ```jsonl 论文列表：请让深度研究工具按 Brief 第 9 节补上")
    for p in papers:
        if p.get("arxiv_id") is None and p.get("arxiv"):
            p["arxiv_id"] = p["arxiv"]
    rep = verify_many(papers)
    made: List[str] = []
    dup: List[str] = []
    if make_cards:
        for row in rep["papers"]:
            if row["status"] != "verified":
                continue
            p = row["input"]
            m = row.get("matched") or {}
            fields = {}
            if p.get("mechanism_abstraction"):
                fields["mechanism"] = "【DR 报告推断，待读原文确认】" + str(p["mechanism_abstraction"])
            if p.get("assumption_challenged"):
                fields["assumption"] = "【DR 报告推断，待读原文确认】" + str(p["assumption_challenged"])
            if p.get("why_relevant"):
                fields["relation"] = "%s（route=%s）" % (p["why_relevant"], p.get("route"))
            slug, _, created = cards.add(m.get("title") or p["title"], m.get("authors") or as_list(p.get("authors")),
                                         m.get("year") or p.get("year"), m.get("venue") or p.get("venue"),
                                         m.get("doi") or p.get("doi"), m.get("arxiv_id") or p.get("arxiv_id"),
                                         m.get("url") or p.get("url"), None, [], [], fields, "%s" % pid, "verified")
            (made if created else dup).append(slug)
            cards.link(slug, project, "deep research %s: %s" % (pid, p.get("why_relevant") or ""))
    suspects = [r for r in rep["papers"] if r["status"] != "verified" or r.get("warnings")]
    L = ["# %s 可疑引用清单" % pid, "",
         "- ❌ unverified：所有数据源都明确找不到 → 极可能是幻觉，**不得引用**。",
         "- ⏳ verify_pending：网络/限流/被拒导致未核验 → 稍后 `rh lit verify` 重试或人工核对。",
         "- ⚠️ 有 warnings：论文存在，但年份/venue 与报告声称不一致。", ""]
    for r in suspects:
        inp = r["input"]
        icon = {"unverified": "❌", "verify_pending": "⏳"}.get(r["status"], "⚠️")
        L.append("- %s %s（声称：%s %s）— %s%s" % (icon, inp.get("title"), inp.get("venue") or "-", inp.get("year") or "-",
                                                r.get("reason") or r.get("method") or "",
                                                ("；" + "；".join(r["warnings"])) if r.get("warnings") else ""))
    if not suspects:
        L.append("（无）")
    atomic_write(pd / "SUSPECTS.md", "\n".join(L) + "\n")
    write_json(pd / "ingest.json", rep)
    meta = read_json(pd / "meta.json", {}) or {}
    meta.update({"status": "ingested", "ingested": now_iso(), "n_papers": rep["total"], "verified": rep["verified"],
                 "unverified": rep["unverified"], "verify_pending": rep["verify_pending"], "cards_created": made,
                 "cards_existing": dup})
    write_json(pd / "meta.json", meta)
    return dict(meta, verdict=rep["verdict"], dir=rel(pd, project))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh drpack", description="深度调研包：生成 Brief / 核验并吸收报告")
    p.add_argument("--project")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--topic", required=True)
    b.add_argument("--obs", action="append", default=[])
    b.add_argument("--hyp", action="append", default=[])
    b.add_argument("--idea")
    b.add_argument("--question")
    b.add_argument("--since", type=int, default=2019)
    i = sub.add_parser("ingest")
    i.add_argument("id")
    i.add_argument("--report", required=True)
    i.add_argument("--no-cards", action="store_true")
    sub.add_parser("list")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        project = find_project(Path(args.project) if args.project else None)
        if args.cmd == "build":
            r = build(project, args.topic, args.obs, args.hyp, args.idea, args.question, args.since)
            print("%s → %s\n把该文件整体粘贴给深度研究工具；拿到报告后：rh drpack ingest %s --report <报告.md>" % (
                r["id"], r["brief"], r["id"]))
            return 0
        if args.cmd == "ingest":
            r = ingest(project, args.id, Path(args.report), not args.no_cards)
            print("%s：%d 篇，已核验 %d，未核验 %d，待核验 %d → %s" % (r["id"], r["n_papers"], r["verified"], r["unverified"],
                                                              r["verify_pending"], r["verdict"]))
            print("新建卡片 %d 张，已存在 %d 张；可疑清单：%s/SUSPECTS.md" % (len(r["cards_created"]), len(r["cards_existing"]), r["dir"]))
            return 1 if r["verdict"] == "BLOCKED" else 0
        if args.cmd == "list":
            d = dr_root(project)
            for pd in sorted(d.iterdir()) if d.is_dir() else []:
                m = read_json(pd / "meta.json", {}) or {}
                print("%s [%s] %s" % (m.get("id", pd.name), m.get("status"), m.get("topic")))
            return 0
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 2
