"""`rh status`: where are we, what is blocked, what to do next."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from . import collection, gates, gradients, ledger, notes, records, outline
from .util import RHError, as_list, read_doc, read_json


def _baseline_verdicts(project: Path) -> Dict[str, str]:
    out = {}
    d = Path(project) / "research" / "baselines"
    if d.is_dir():
        for sub in sorted(d.iterdir()):
            f = sub / "config_alignment.md"
            if f.is_file():
                try:
                    m, _ = read_doc(f)
                    from .collection import inactive_evidence
                    if not inactive_evidence(project, as_list(m.get("repro_exps"))):
                        out[sub.name] = str(m.get("verdict") or "PENDING")
                except Exception:
                    out[sub.name] = "MALFORMED"
    return out


def recent_handoffs(project: Path, n: int = 8) -> List[Dict[str, Any]]:
    from .collection import filed
    hidden = filed(project)
    d = Path(project) / ".research" / "handoffs"
    out = []
    if d.is_dir():
        for h in sorted(d.iterdir(), reverse=True):
            if len(out) >= n:
                break
            if h.name in hidden:
                continue
            meta = read_json(h / "meta.json", {}) or {}
            out.append({"id": h.name, "tier": meta.get("tier"), "status": meta.get("status"),
                        "purpose": meta.get("purpose"), "task": meta.get("task"),
                        "started": meta.get("started"), "duration_sec": meta.get("duration_sec")})
    return out


def compute(project: Path, refresh: bool = True) -> Dict[str, Any]:
    """Project status. refresh=False never writes (used by the read-only dashboard)."""
    project = Path(project)
    if refresh:
        ledger.refresh_all(project)
    charter = gates.gate_charter(project)
    bverd = _baseline_verdicts(project)
    good_baselines = [k for k, v in bverd.items() if v in ("REPRODUCED", "PARTIAL") and gates.gate_baseline(project, k).passed]
    obs = records.list_records(project, "obs")
    hyps = records.list_records(project, "hyp")
    ideas = records.list_records(project, "idea")
    decs = records.list_records(project, "decision", status="open")
    all_tasks = records.list_records(project, "task")
    tasks = [t for t in all_tasks if t.get("status") not in ("done", "cancelled")
             and (t.get("dispatch") or {}).get("stage") != "framed"
             and not (t.get("_withdrawn") and t.get("status") == "review")]
    dispatches = [t for t in all_tasks if isinstance(t.get("dispatch"), dict) and t["dispatch"].get("is_dispatch")]
    exps = ledger.list_exps(project)
    backed = gates.supported_ids(exps)
    method_ok = (project / "research" / "method" / "METHOD.md").is_file() and gates.gate_method(project).passed
    reading_ok = _reading_done(project)
    stages = [
        ("charter", "课题章程", charter.passed,
         "research-copilot：用大白话说清兴趣、导师/毕业要求、算力和模糊想法，写进 research/project.md"),
        ("reading", "已积累阅读材料", reading_ok,
         "web-research：生成网页版 GPT 调研任务包 → 人类带回结果 → rh web ingest 核验书目，AI 按用途分级，只把疑问交给研究员"),
        ("baselines", "强 Baseline 复现", bool(good_baselines),
         "baseline-scout → baseline-audit：至少 1 个（建议 2–3 个）Baseline 通过 `rh gate baseline`"),
        ("diagnosis", "现象与边界诊断", any(o.get("systematic") or o.get("status") in ("confirmed","explained") for o in obs
                                            if o.get("status") != "dismissed"),
         "记录可复核的现象、反例或边界。多基线同向失效才标系统性"),
        ("hypotheses", "假设被探针支持", any(h.get("status") == "supported" and h["id"] in backed for h in hyps),
         "probe-loop：为 OBS 写可证伪假设 H，先跑最便宜的探针"),
        ("idea", "Idea 通过门禁", any(i.get("verdict") == "PURSUE" and gates.gate_idea(project, i["id"]).passed for i in ideas),
         "idea-gate：Carbon 提出 × Astra 审稿 → 人类拍板 PURSUE/REFINE/PROBE/ABANDON"),
        ("method", "方法学闭环", method_ok, "method-design：递进因果链 + 逻辑闭环图 + 减法消融计划"),
        ("experiments", "主实验与消融", any(e.get("kind") in ("main", "ablation") and e.get("status") == "succeeded" for e in exps),
         "exp-ledger：按 EXPERIMENT_PLAN 跑主实验与逐模块消融"),
    ]
    nxt = next((s for s in stages if not s[2]), None)
    pj = project / "research" / "project.md"
    title, pmeta = "", {}
    if pj.is_file():
        try:
            pmeta = read_doc(pj)[0]
            title = pmeta.get("title", "")
        except Exception:
            title = "(project.md 解析失败)"
    try:
        nsum = notes.summary(project)
    except Exception:  # notes are optional; never break status
        nsum = {"open_todos": [], "pinned": [], "recent": [], "total": 0}
    questions = records.list_records(project, "why")
    funnel = _funnel(project, exps, method_ok)
    pending = []
    try:
        requests = outline.summary(outline.trees(project, dispatches, exps))
        pending = gradients.entries(project, tasks=all_tasks, exps=exps, pending=True)
    except RHError as exc:
        requests = ["  问题索引待核　" + str(exc)]
    from . import hub, relay
    try:
        batons = [{k: b.get(k) for k in ("id", "task", "line", "author", "channel", "holder", "todo", "mode",
                                         "send_to", "step", "steps", "decisions", "issues")}
                  for b in relay.active(project)]
    except (RHError, OSError, ValueError):
        batons = []
    try:
        hub_note = hub.stale(project) or ""
    except (RHError, OSError, ValueError):
        hub_note = ""
    return {
        "relay": batons,
        "hub_reminder": hub_note,
        "request_summary": requests,
        "gradient_requests": pending,
        "confirm_batches": outline.confirm_batches(project),
        "data_checks": (project / "research/data-checks.json").is_file(),
        "funnel": funnel,
        "questions": [{"id": q["id"], "title": q.get("title"), "status": q.get("status")} for q in questions
                      if q.get("status") in ("candidate", "exploring")],
        "title": title,
        "stage_mode": pmeta.get("stage_mode") or "focused",
        "direction": pmeta.get("current_direction") or pmeta.get("task") or pmeta.get("rough_idea") or "",
        "notes": nsum,
        "stages": [{"key": k, "label": lbl, "done": done, "hint": hint} for k, lbl, done, hint in stages],
        "next": {"key": nxt[0], "hint": nxt[3]} if nxt else None,
        "blocking_decisions": [d for d in decs if d.get("blocking")],
        "open_decisions": decs,
        "tasks": tasks,
        "dispatches": dispatches,
        "running": [e for e in exps if e.get("status") == "running"],
        "review_debt": ledger.review_debt(project),
        "baselines": bverd,
        "counts": {"obs": len(obs), "hyp": len(hyps), "idea": len(ideas), "exp": len(exps)},
        "handoffs": recent_handoffs(project, 5),
    }


def _funnel(project: Path, exps: List[Dict[str, Any]], method_ok: bool) -> List[Dict[str, Any]]:
    """The research funnel of docs/DESIGN_SOUL.md, as counts a human can read at a glance."""
    from . import constraints, findings
    from .util import read_json
    try:
        hard = constraints.active(project)
    except RHError:
        hard = None
    lib = read_json(project / "research" / "lit" / "library.json", []) or []
    try:
        board = findings.board(project)
    except Exception:
        board = {"findings": [], "folded": [], "pains": []}
    shown = board["findings"] + board["folded"]
    explore = [e for e in exps if e.get("kind") in ("explore", "probe", "diagnosis")
               and ledger.human_view(project, e)["category"] != "infra"]
    return [
        {"key": "constraints", "label": "硬约束", "count": len(hard) if hard is not None else None, "hint": "rh constraint add"},
        {"key": "lit", "label": "资料", "count": len(lib), "hint": "web-research"},
        {"key": "explore", "label": "探索实验", "count": len(explore), "hint": "explore"},
        {"key": "findings", "label": "发现", "count": len(shown),
         "extra": "%d 条标红" % sum(1 for f in shown if f.get("starred"))},
        {"key": "pains", "label": "痛点", "count": len(board["pains"]),
         "extra": "%d 条立得住" % sum(1 for x in board["pains"] if x.get("verdict") == "standing")},
        {"key": "method", "label": "方法", "count": 1 if method_ok else 0, "hint": "method-design"},
    ]


def _reading_done(project: Path) -> bool:
    lit = Path(project) / "research" / "lit"
    if (lit / "library.json").is_file():
        if any(p.get("verify") == "verified" and p.get("retention_tier") in ("full", "partial")
               for p in read_json(lit / "library.json", [])):
            return True
    elif (lit / "READING_LIST.md").is_file() and (lit / "READING_LIST.md").stat().st_size:
        return True  # pre-catalog project
    try:
        from .lit import search as SR

        return SR.coverage(project).passed
    except Exception:
        return False


def render(st: Dict[str, Any]) -> str:
    L = ["# 课题：%s" % (st["title"] or "(未命名)")]
    if st.get("funnel"):
        L.append("研究漏斗：" + " → ".join("%s %s" % (f["label"], f["count"] if f["count"] is not None else "读取失败") for f in st["funnel"]))
        L.append("开工必读：research/CONSTRAINTS.md（硬约束）、research/HUMAN_FOCUS.md（研究员标红与不关心）")
    if st.get("direction"):
        L.append("🧭 当前方向（%s）：%s" % ("探索期" if st.get("stage_mode") == "exploring" else "已收敛", st["direction"]))
    L.append("")
    nts = st.get("notes") or {}
    if st.get("relay"):
        L.append("🔁 接力进行中（rh relay 编号 给出研究员要转发的原话；研究员是唯一的传话人）：")
        for b in st["relay"]:
            L.append("   %s %s · 执笔 %s · 轮到%s：%s" % (b["id"], "收获" if b["mode"] == "results" else "方案",
                                                 b["author"], b["holder"], b["todo"]))
        L.append("")
    if st.get("hub_reminder"):
        L += ["☁ " + st["hub_reminder"], ""]
    if st.get("gradient_requests"):
        L.append("研究员已标记，接手时请先归纳这些线索。只解释已有结果，用 rh gradient finish G编号 --text '…' 记录。")
        L.extend("  " + gradients.render(row) for row in st["gradient_requests"])
    if nts.get("pinned") or nts.get("open_todos"):
        L.append("📌 人类笔记（Agent 必须遵从；全文 research/notes/HUMAN_NOTES.md）：")
        for n in (nts.get("pinned") or []) + [t for t in nts.get("open_todos") or [] if not t.get("pinned")]:
            L.append("   %s %s %s" % (n["id"], notes.TYPES.get(n["type"], n["type"]), n["text"].splitlines()[0][:90]))
        L.append("")
    pending_disp = [
        t for t in (st.get("dispatches") or [])
        if t.get("status") not in ("done", "cancelled")
        and (t.get("dispatch") or {}).get("stage") in ("awaiting_frame", "awaiting_plan", "changes_requested")
    ]
    if pending_disp:
        L.append("📬 人类看板派活与聊天委托（优先读 research-copilot 的 references/dispatch.md。主线先定调，实验方案取证后用 rh task plan --evidence 送审，获批再跑）")
        for t in pending_disp:
            dm = t.get("dispatch") or {}
            st_lbl = "待按人类意见修改方案" if dm.get("stage") == "changes_requested" else "待出人话方案"
            if dm.get("mode") == "explore_only":
                st_lbl = "只读摸底，直接答复"
            elif dm.get("mode") == "mainline":
                st_lbl = "主线定调，只写 task frame，不排实验"
            elif dm.get("root"):
                st_lbl += "，先看 rh task tree %s --overview" % dm["root"]
            if dm.get("via") == "chat":
                st_lbl = "聊天 · " + st_lbl
            L.append("   %s [%s] %s" % (t["id"], st_lbl, (dm.get("prompt") or t.get("title") or "").splitlines()[0][:100]))
        L.append("")
    if st.get("request_summary"):
        L += ["原始委托与覆盖范围（先读 rh task tree T编号 --overview，再用 rh task tree T编号 核对各轮证据）",
              *st["request_summary"], ""]
    if st.get("confirm_batches"):
        L.append("按批确认已开启。先展示主线和本批清单，批准只覆盖本批。收起的实验、旧交付与日志不作依据。")
    if st.get("data_checks"):
        L += ["已有数据核查　rh data find 库名 --base 数据根目录。先复用同范围事实，只补会改变判断的差异。", ""]
    if st["blocking_decisions"]:
        L.append("🛑 等待人类拍板（阻塞）：")
        for d in st["blocking_decisions"]:
            L.append("   %s  %s  → rh decide show %s" % (d["id"], d.get("question") or d.get("title"), d["id"]))
        L.append("")
    L.append("阶段：")
    for s in st["stages"]:
        L.append("  %s %s" % ("✅" if s["done"] else "⬜", s["label"]))
    if st.get("questions"):
        L += ["追问（rh why tree）：" + "、".join(q["id"] for q in st["questions"][-8:])]
    if st["tasks"]:
        L += ["", "进行中的任务："]
        for t in st["tasks"]:
            L.append("  %s [%s] owner=%s  %s" % (t["id"], t.get("status"), t.get("owner") or "-", t.get("title")))
    if st["running"]:
        L += ["", "运行中的实验：" + ", ".join("%s(%s)" % (e["id"], e.get("title")) for e in st["running"])]
    if st["review_debt"]:
        L += ["", "📝 复盘债：" + ", ".join("%s(%sh)" % (d["id"], d["age_hours"]) for d in st["review_debt"])]
    if st["baselines"]:
        L += ["", "Baseline：" + ", ".join("%s=%s" % kv for kv in st["baselines"].items())]
    c = st["counts"]
    L += ["", "记录：OBS %d · H %d · Idea %d · EXP %d" % (c["obs"], c["hyp"], c["idea"], c["exp"])]
    return "\n".join(L)


def trail(project: Path, root_id: str, depth: int = 6) -> Dict[str, Any]:
    """Evidence lineage graph from a record or experiment back to its sources."""
    from .inquiry import external_sources
    external = external_sources(project)
    from .collection import filed
    hidden = filed(project)
    settings = records.thought_settings(project)
    nodes: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, str]] = []

    def meta_of(rid: str) -> Dict[str, Any]:
        if rid in external:
            return dict(external[rid], id=rid)
        if rid in hidden or settings.get(rid, {}).get("deleted_at"):
            return {"id": rid, "title": "已移入回收站", "kind": "deleted"}
        if rid.startswith("CARD:"):
            return {"id": rid, "title": rid[5:], "kind": "card"}
        if rid.startswith("EXP-"):
            m = ledger.load_meta(project, rid)
            refs = {"hypothesis": m.get("hypothesis"), "compare_to": m.get("compare_to")}
            title = ledger.human_view(project, m)["display"].get("title") or m.get("title")
            return {"id": rid, "title": title, "kind": "exp", "status": m.get("status"),
                    "_refs": [(k, v) for k, v in refs.items() if v]}
        m, _, _ = records.load(project, rid)
        if records.withdrawn_source(project, records.kind_of(rid), m):
            return {"id": rid, "title": "实验依据已收起", "kind": "deleted"}
        if rid in collection.visibility(project)["withdrawn"]:
            m.pop("delivery", None)
        return {"id": rid, "title": m.get("title"), "kind": records.kind_of(rid), "status": m.get("status"),
                "verdict": m.get("verdict"), "_refs": records.refs_in(m)}

    def visit(rid: str, d: int, ancestors=()) -> None:
        if rid in nodes or d < 0:
            return
        try:
            m = meta_of(rid)
        except RHError:
            nodes[rid] = {"id": rid, "title": "(missing)", "kind": "missing"}
            return
        refs = m.pop("_refs", [])
        nodes[rid] = m
        if d == 0:
            return
        path = ancestors + (rid,)
        for field, ref in dict.fromkeys(refs):
            if ref in path:
                continue
            edges.append({"from": rid, "to": ref, "field": field.split(".")[0]})
            visit(ref, d - 1, path)

    visit(root_id, depth)
    return {"root": root_id, "nodes": list(nodes.values()), "edges": edges}


def render_trail(t: Dict[str, Any]) -> str:
    by = {n["id"]: n for n in t["nodes"]}
    kids: Dict[str, List[Dict[str, str]]] = {}
    for e in t["edges"]:
        kids.setdefault(e["from"], []).append(e)
    lines: List[str] = []

    def walk(rid: str, depth: int, field: str, seen: set) -> None:
        n = by.get(rid, {"title": "?"})
        tag = n.get("verdict") or n.get("status") or ""
        head = ("└─(%s) " % field) if field else ""
        lines.append("%s%s%s %s%s" % ("   " * depth, head, rid, n.get("title") or "", (" [%s]" % tag) if tag else ""))
        if rid in seen:
            return
        for e in kids.get(rid, []):
            walk(e["to"], depth + 1, e["field"], seen | {rid})

    walk(t["root"], 0, "", set())
    return "\n".join(lines)
