"""Research dashboard: stdlib http.server + offline HTML, CSS and JavaScript.

Reads experiments/, research/ and .research/handoffs/ (status is computed with refresh=False).
It is also the *human channel*: notes, direction changes, GPT-web replies, reading states, task
approvals and decisions can be made by clicking, so a person never has to type commands.

Write safety (guards against mistakes and other web pages, not against a determined local program):
  * writes are accepted only when bound to loopback (use  ssh -L 8765:127.0.0.1:8765 <server>);
  * each launch embeds a random token in the page; every POST must echo it in X-RH-Token;
  * Content-Type must be application/json (a cross-site form cannot send that without a CORS
    preflight, which this server never answers), Host must be the loopback address, and a
    present Origin must match it;
  * approvals and decisions are journaled with via=dashboard and the browser's user agent.
  AGENTS.md forbids agents from calling the write API; `--read-only` disables it entirely.
"""
from __future__ import annotations

import argparse
import csv
import hmac
import io
import json
import mimetypes
import secrets
import os
import re
import sys
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import __version__, ledger, notes, records, status, timeline, webresearch
from .. import inquiry, collection, constraints, findings, playbook, outline
from .. import briefing, consult, gradients, hub, looks, relay, story as linestory
from ..lit import library, intake, venues
from ..util import RHError, as_list, find_project, read_doc, read_json

STATIC = Path(__file__).resolve().parent / "static"
DOCS = Path(__file__).resolve().parents[2] / "docs"
READABLE_ROOTS = ("experiments", "research", ".research/handoffs")
MAX_FILE = 2 * 1024 * 1024
MAX_BODY = 5 * 1024 * 1024
LOOPBACK = ("127.0.0.1", "localhost", "::1")
LOWER_BETTER = re.compile(r"loss|err|error|hd95|hd\b|assd|asd|ece|fpr|fnr|time|latency|mae|mse|rmse|nll|perplexity|fid\b|lpips|wer|cer|brier", re.I)


def _tail(path: Path, n: int = 200, cap: int = 256 * 1024) -> str:
    if not path.is_file():
        return ""
    size = path.stat().st_size
    with open(path, "rb") as fh:
        if size > cap:
            fh.seek(size - cap)
        data = fh.read().decode("utf-8", errors="replace")
    return "\n".join(data.splitlines()[-n:])


def _pid_state(meta: Dict[str, Any], project: Path) -> Optional[str]:
    """Read-only view of a 'running' experiment whose process is gone (no refresh/write here)."""
    if meta.get("status") == "running" and not ledger._pid_alive(meta.get("pid")):
        d = meta.get("_dir")
        return "finished-unrefreshed" if d and (Path(project) / d / "exit_code").is_file() else "probably-lost"
    return None


def metric_direction(name: str, overrides: Dict[str, str]) -> str:
    if name in overrides:
        return overrides[name]
    return "lower" if LOWER_BETTER.search(name) else "higher"


class Views:
    def __init__(self, project: Path):
        self.project = Path(project).resolve()

    # -- helpers -----------------------------------------------------------
    def _project_meta(self) -> Dict[str, Any]:
        pm = self.project / "research" / "project.md"
        try:
            return read_doc(pm)[0] if pm.is_file() else {}
        except Exception:
            return {}

    def _materials(self):
        """Only explicit reading material installed by the project's selected packs."""
        base = self.project / "research/packs"
        out = []
        for name in playbook.applied(self.project):
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
                continue
            path = base / name / "desk.json"
            if path.resolve() != path or not path.is_file() or path.stat().st_size > 512000:
                continue
            item = read_json(path)
            if isinstance(item, dict) and isinstance(item.get("sections"), list):
                out.append({k: item.get(k) for k in ("title", "description", "sections")})
        return out

    def _method_chain(self):
        path = self.project / "research/method/METHOD.md"
        if not path.is_file() or path.resolve() != path:
            return []
        try:
            meta, _ = read_doc(path)
        except (RHError, OSError, ValueError):
            return []
        chain = []
        for m in as_list(meta.get("modules")):
            if not isinstance(m, dict):
                continue
            src = m.get("borrowed_from") or ""
            chain.append({"source": src.get("title") if isinstance(src,dict) else str(src),
                          "addresses": [r for r in as_list(m.get("addresses")) if isinstance(r,str)],
                          **{k:m.get(k) for k in ("name","expected_effect","builds_on","effect","side_effect")
                             if isinstance(m.get(k), str)}})
        return chain

    def _exps(self) -> List[Dict[str, Any]]:
        out = []
        for m in ledger.list_exps(self.project):
            m["pid_state"] = _pid_state(m, self.project)
            out.append(m)
        return out

    # -- endpoints ---------------------------------------------------------
    def summary(self, *, requested_advice=False) -> Dict[str, Any]:
        st = status.compute(self.project, refresh=False)
        exps = self._exps()
        handoffs = self.handoffs(limit=200)
        attention: List[Dict[str, Any]] = []
        for d in st["open_decisions"]:
            sides = [v for v in as_list(d.get("views")) if isinstance(v, dict)
                     and isinstance(v.get("who"), str) and isinstance(v.get("text"), str)]
            attention.append({"kind": "decision", "level": "critical" if d.get("blocking") else "warning", "id": d["id"],
                              "title": d.get("question") or d.get("title"), "options": as_list(d.get("options")),
                              "recommendation": d.get("recommendation"), "path": d.get("_path"), "views": sides[:2],
                              "action": "在下方选择选项拍板，或终端 rh decide resolve %s --option …" % d["id"]})
        hub = library.hub(self.project)
        inbox = hub["inbox"]
        asks = [r for r in inbox if r.get("ask_human")]
        if asks:
            attention.append(dict(kind="lit_triage",level="warning",id="INBOX",
                title="AI 拿不准的文献 %d 篇，等你看一眼" % len(asks),
                action="打开文献待选择区：每篇附有 AI 拿不准的原因"))
        elif inbox:
            attention.append(dict(kind="lit_triage",level="info",id="INBOX",
                title="%d 篇文献还没分级" % len(inbox),
                action="对 Agent 说“给文献分级”，或自己在文献待选择区点选"))
        board = self._board()
        for pain in board["pains"]:
            if pain["verdict"] == "pending" and all(c["state"] == "ok" for c in pain["criteria"]):
                attention.append({"kind": "pain_verdict", "level": "warning", "id": pain["id"], "title": pain["title"],
                                  "action": "四条依据都齐了，到「发现与痛点」判断它是否立得住"})
        for w in webresearch.list_packets(self.project):
            if w.get("status") == "ready":
                attention.append({"kind": "courier", "level": "warning", "id": w["id"], "title": w.get("title"),
                                  "action": "到「网页调研」复制提示词，交给 ChatGPT 网页版"})
            elif w.get("status") == "replied":
                attention.append({"kind": "ingest", "level": "warning", "id": w["id"], "title": w.get("title"),
                                  "action": "对 Agent 说：把 %s 入库（或 rh web ingest %s）" % (w["id"], w["id"])})
        for b in st.get("relay") or []:
            # The researcher is the only messenger. Decisions and plan approvals have their own cards.
            stage = b["steps"][b["step"]] if isinstance(b.get("step"), int) else ""
            if b["holder"] == "研究员" and b.get("send_to"):
                attention.append({"kind": "advisor_courier", "level": "warning", "id": b["id"], "task": b["task"],
                                  "title": "%s · %s：转给 %s" % (b["task"], stage, b["send_to"]), "relay": b,
                                  "issues": b.get("issues") or [], "action": b["todo"]})
            elif b["holder"] == relay.LOCAL:
                attention.append({"kind": "advisor_review", "level": "info", "id": b["id"], "task": b["task"],
                                  "title": "%s · %s：等本地助手" % (b["task"], stage), "relay": b, "action": b["todo"]})
        if st.get("hub_reminder"):
            attention.append({"kind": "hub", "level": "info", "id": "HUB", "title": st["hub_reminder"],
                              "action": "对本地助手说“推送到公开仓库”，或运行 rh hub push"})
        for look in self._looks(open_only=True):
            attention.append({"kind": "look", "level": "warning", "id": look["id"], "title": look["ask"], "look": look,
                              "action": "看图后选“看到了反常 / 看起来正常 / 说不准”，可以写一句你看到了什么"})
        for t in st["tasks"]:
            disp = t.get("dispatch") if isinstance(t.get("dispatch"), dict) else None
            hplan = t.get("human_plan") or (disp.get("plan") if disp else None)
            if t.get("status") in ("todo", "blocked") and (
                (not disp and t.get("owner", "").startswith(("codex", "agy")) and t.get("write_scope"))
                or (disp and disp.get("stage") == "plan_ready" and hplan)
            ):
                attention.append({"kind": "approval", "level": "warning", "id": t["id"], "title": t.get("title"),
                                  "owner": t.get("owner"), "write_scope": as_list(t.get("write_scope")),
                                  "acceptance": as_list(t.get("acceptance")),
                                  "human_plan": hplan, "dispatch": disp, "review_version": records.review_version(t),
                                  "briefing": briefing.card(self.project, t),
                                  "action": "审阅方案和依据后点「批准方案」"})
            if t.get("status") == "review" and not t.get("_withdrawn"):
                attention.append({"kind": "review", "level": "warning", "id": t["id"], "title": t.get("title"),
                                  "owner": t.get("owner"), "human_plan": hplan,
                                  "delivery": t["delivery"] if isinstance(t.get("delivery"),str) else "",
                                  "action": "确认结果无误后点「验收归档」"})
        for h in handoffs:
            if h.get("scope_violations"):
                attention.append({"kind": "violation", "level": "critical", "id": h["id"],
                                  "title": "%s 交接期间，范围外文件有变化：%s" % (h.get("tier"), ", ".join(h["scope_violations"][:5])),
                                  "action": "快照包含同时工作的会话，需结合交接记录核对来源。"})
        for e in exps:
            if e.get("pid_state") == "probably-lost":
                attention.append({"kind": "lost", "level": "serious", "id": e["id"], "title": e.get("title"),
                                  "action": "rh exp refresh %s" % e["id"]})
        for d in st["review_debt"]:
            attention.append({"kind": "debt", "level": "serious", "id": d["id"],
                              "title": "%s（结束 %sh 未复盘）" % (d.get("title"), d["age_hours"]),
                              "action": "rh exp close %s --verdict … --conclusion …" % d["id"]})
        order = {"critical": 0, "serious": 1, "warning": 2, "info": 4}
        attention.sort(key=lambda a: order.get(a["level"], 3))
        by_status: Dict[str, int] = {}
        for e in exps:
            by_status[e.get("status", "?")] = by_status.get(e.get("status", "?"), 0) + 1
        pm = self._project_meta()
        recent = [e for e in timeline.events(self.project, 120) if e["kind"] in
                  ("exp", "why", "decision", "obs", "hyp", "idea", "direction", "note")][:5]
        all_notes = notes.list_notes(self.project)
        note_by_ref: Dict[str, List[Dict[str, Any]]] = {}
        for n in all_notes:
            for ref in (n.get("about") or []):
                note_by_ref.setdefault(ref, []).append(n)
        research_exps = []
        infra_count = 0
        for e in reversed(exps):
            hv = ledger.human_view(self.project, e)
            if hv["category"] == "infra":
                infra_count += 1
                continue
            if hv["off_home"] or hv["display"].get("priority") == "support":
                continue
            if not (hv["takeaway"] or hv["display"].get("rows") or hv["figures"]):
                continue
            concl = e.get("conclusion") if isinstance(e.get("conclusion"), dict) else {}
            research_exps.append({
                "id": e["id"], "dir": e.get("_dir"), "title": e.get("title"), "kind": e.get("kind"), "status": e.get("status"),
                "pid_state": e.get("pid_state"), "verdict": concl.get("verdict"),
                "created": e.get("created"), "ended": e.get("ended"),
                "human": hv, "n_notes": len(note_by_ref.get(e["id"], [])),
            })
        active_tasks = []
        for t in st["tasks"]:
            if t.get("status") in ("approved", "in_progress"):
                disp = t.get("dispatch") if isinstance(t.get("dispatch"), dict) else {}
                plan = t.get("human_plan") or disp.get("plan") or {}
                active_tasks.append({
                    "id": t["id"], "title": t.get("title"), "status": t.get("status"),
                    "owner": t.get("owner"), "summary": plan.get("summary") or disp.get("prompt") or "",
                })
        open_dispatches = [
            t for t in (st.get("dispatches") or [])
            if (t.get("dispatch") or {}).get("stage") != "framed" and t.get("status") not in ("done", "cancelled") and not (
                t.get("_withdrawn") and t.get("status") == "review")
        ]
        # Anchor the overview on the latest intentionally selected comparison.
        featured = next((e for e in research_exps if e["human"]["display"].get("priority")=="main"),None)
        if not featured:
            featured = next((e for e in research_exps if e["human"]["display"].get("rows")), None)
        if not featured and research_exps:
            featured = research_exps[0]
        # One result per original question, even when many rounds finished together.
        try:
            locations = outline.positions(self.project, st["dispatches"], exps)
        except RHError:
            locations = {}
        tasks = {e["id"]: e.get("task") for e in exps}
        def main_line(e):
            return locations.get(e["id"], {}).get("root") or tasks[e["id"]] or e["id"]
        seen = {main_line(featured)} if featured else set()
        others = []
        for exp in research_exps:
            key = main_line(exp)
            if key not in seen:
                seen.add(key)
                others.append(exp)
        constraint_error = ""
        try:
            hard = self._constraints()
        except RHError:
            hard = []
            constraint_error = "硬约束暂时无法读取。已保留原记录，请让助手核对后再开始研究。"
        return {"featured":featured, "recent": recent, "recent_exps": others[:4], "active_tasks": active_tasks,
                "n_open_dispatches": len(open_dispatches),
                "n_inbox": len(inbox), "n_asks": len(asks), "materials": self._materials(),
                "has_constraints": constraints.path(self.project).exists(),
                "n_papers": sum(len(v) for v in hub["library"].values()),
                "advice": inquiry.suggest(self.project, st) if requested_advice else [], "questions": st["questions"],
                "version": __version__, "project": str(self.project), "title": st["title"],
                "meta": {k: pm.get(k) for k in ("task", "domain", "target_venues", "research_questions", "metrics", "datasets",
                                                "stage_mode", "current_direction", "rough_idea", "interests",
                                                "advisor_requirements", "graduation_requirements", "compute", "deadline")},
                "direction": st.get("direction"), "stage_mode": st.get("stage_mode"), "notes": st.get("notes"),
                "stages": st["stages"], "attention": attention, "baselines": st["baselines"],
                "funnel": st.get("funnel") or [], "hard_constraints": hard, "constraint_error": constraint_error,
                "starred_findings": [{k: r.get(k) for k in ("id", "title", "plain", "magnitude")}
                                     for r in board["findings"] + board["pains"] if r.get("starred")][:5],
                "counts": dict(st["counts"], **{"exp_" + k: v for k, v in by_status.items()},
                               exp_research=len(exps)-infra_count, exp_infra=infra_count),
                "running": [{"id": e["id"], "title": e.get("title"), "started": e.get("started"),
                             "pid_state": e.get("pid_state")} for e in exps if e.get("status") == "running"]}

    # ─── research funnel: constraints, findings, pains (docs/DESIGN_SOUL.md) ──────────
    def _constraints(self) -> List[Dict[str, Any]]:
        rows = constraints.active(self.project)
        return [{k: c.get(k) for k in ("id", "text", "kind", "public", "source", "by", "created")} for c in rows]

    def _board(self) -> Dict[str, Any]:
        try:
            return findings.board(self.project)
        except Exception:
            return {"findings": [], "folded": [], "dismissed": [], "pains": [], "dismissed_pains": []}

    def constraints_view(self) -> Dict[str, Any]:
        rows = constraints.load(self.project)
        return {"active": self._constraints(), "kinds": constraints.KINDS,
                "retired": [{k: c.get(k) for k in ("id", "text", "kind", "retired_at", "retired_reason")}
                            for c in rows if c.get("status") == "retired"]}

    def findings_view(self) -> Dict[str, Any]:
        """The findings wall. Rows carry what was expected, what was seen and how big it is; never a next step."""
        b = self._board()

        def clean(r: Dict[str, Any]) -> Dict[str, Any]:
            out = {k: v for k, v in r.items() if not k.startswith("_") and k not in findings.NO_NEXT}
            out["file"] = r.get("_path")
            return out

        live = {m.get("id") for m in ledger.list_exps(self.project)}
        for f in b["findings"] + b["folded"]:
            f["exps"] = [e for e in f["exps"] if e in live]
        raw_pains = {p["id"]: p for p in records.list_records(self.project, "pain")}
        for pain in b["pains"]:
            raw = raw_pains.get(pain["id"], {})
            evidence = {"verified_by": [e for e in as_list(raw.get("verified_by")) if isinstance(e,str) and e in live]}
            for field, keys in (("harm_sources", ("ref", "says")), ("prior_work", ("ref", "gap")),
                                ("naive_fixes", ("exp", "fix", "result", "source"))):
                evidence[field] = [{k: item[k] for k in keys if isinstance(item.get(k), str)}
                                   for item in as_list(raw.get(field)) if isinstance(item, dict)
                                   and (field != "naive_fixes" or str(item.get("exp")) in live)]
            pain["evidence"] = evidence
        try:
            cov = playbook.coverage(self.project)
            families = [{"family": f["family"], "used": len(f["used"])} for f in cov["families"]]
        except Exception:
            families = []
        try:
            lens_names = {e["id"]: e.get("title") for rows in playbook.lenses(self.project).values() for e in rows}
        except Exception:
            lens_names = {}
        for r in b["findings"] + b["folded"] + b["dismissed"]:
            r["lens_name"] = lens_names.get(str(r.get("lens") or ""))
        return {"findings": [clean(r) for r in b["findings"]], "folded": [clean(r) for r in b["folded"]],
                "dismissed": [clean(r) for r in b["dismissed"]],
                "pains": [clean(p) for p in b["pains"]], "dismissed_pains": [clean(p) for p in b["dismissed_pains"]],
                "verdicts": {k: v for k, v in findings.VERDICTS.items() if k != "pending"},
                "coverage": families}

    def experiments(self) -> Dict[str, Any]:
        exps = self._exps()
        tasks = records.list_records(self.project, "task")
        titles = {t["id"]: t["title"] for t in tasks}
        try:
            positions = outline.positions(self.project, tasks, exps)
        except RHError:
            positions = {}
        overrides = {str(k): str(v) for k, v in (self._project_meta().get("metric_directions") or {}).items()}
        all_notes = notes.list_notes(self.project)
        note_by_exp: Dict[str, List[Dict[str, Any]]] = {}
        for n in all_notes:
            if n["type"] == "direction":
                continue
            for ref in (n.get("about") or []):
                if str(ref).startswith("EXP-"):
                    note_by_exp.setdefault(str(ref), []).append(n)
        metrics, slices = [], []
        rows = []
        cat_counts = {"research": 0, "infra": 0}
        for e in exps:
            m = e.get("metrics") or {}
            for k in (m.get("overall") or {}):
                if k not in metrics:
                    metrics.append(k)
            for s, vals in (m.get("slices") or {}).items():
                for k in vals or {}:
                    if k not in metrics:
                        metrics.append(k)
                if s not in slices:
                    slices.append(s)
            concl = e.get("conclusion") if isinstance(e.get("conclusion"), dict) else {}
            hv = ledger.human_view(self.project, e)
            cat_counts[hv["category"]] = cat_counts.get(hv["category"], 0) + 1
            row = {k: e.get(k) for k in ("id", "title", "kind", "status", "hypothesis", "baseline", "compare_to",
                                         "created", "started", "ended", "owner", "tags", "pid_state", "purpose",
                                         "legacy_path", "dataset", "params", "task", "question_ref")}
            row.update({
                "line": positions.get(e["id"]) or {
                    "root": e.get("task") or "", "goal": titles.get(e.get("task")) or "未关联主线",
                    "key": "", "question": "待归类"},
                "metrics": m,
                "verdict": concl.get("verdict"),
                "conclusion_text": concl.get("text"),
                "observed": concl.get("observed"),
                "attribution": concl.get("attribution"),
                "dir": e.get("_dir"),
                "human": hv,
                "human_notes": note_by_exp.get(e["id"], []),
            })
            rows.append(row)
        return {**self._reflections(exps, tasks), "metrics": metrics, "slices": slices, "category_counts": cat_counts,
                "directions": {k: metric_direction(k, overrides) for k in metrics}, "rows": rows}

    def _parse_table_preview(self, relpath: str, max_rows: int = 30) -> Optional[Dict[str, Any]]:
        target = (self.project / relpath).resolve()
        try:
            target.relative_to((self.project / "experiments").resolve())
        except ValueError:
            return None
        if not target.is_file() or records.restricted_file(self.project, target) or target.stat().st_size > 512 * 1024:
            return None
        ext = target.suffix.lower()
        if ext not in (".csv", ".tsv"):
            return None
        delim = "\t" if ext == ".tsv" else ","
        try:
            txt = target.read_text(encoding="utf-8", errors="replace")
            reader = list(csv.reader(io.StringIO(txt), delimiter=delim))
        except Exception:
            return None
        if not reader:
            return None
        headers = [str(c) for c in reader[0][:16]]
        body = [[str(c) for c in r[:16]] for r in reader[1:max_rows + 1] if any(str(x).strip() for x in r)]
        return {"path": relpath, "name": target.name, "headers": headers, "rows": body,
                "truncated": len(reader) - 1 > max_rows}

    def experiment(self, exp_id: str) -> Dict[str, Any]:
        meta = ledger.load_meta(self.project, exp_id)
        d = self.project / meta["_dir"]
        files = []
        for p in sorted(d.rglob("*")):
            if p.is_file() and len(files) < 300:
                files.append({"path": str(p.relative_to(self.project)), "size": p.stat().st_size})
        summary = (d / "summary.md").read_text(encoding="utf-8", errors="replace") if (d / "summary.md").is_file() else ""
        meta["pid_state"] = _pid_state(meta, self.project)
        hv = ledger.human_view(self.project, meta)
        table_previews = []
        for tp in hv.get("tables") or []:
            rel_tp = tp if tp.startswith(("experiments/", "research/")) else (meta["_dir"] + "/" + tp)
            parsed = self._parse_table_preview(rel_tp)
            if parsed:
                table_previews.append(parsed)
        return {"meta": meta, "human": hv, "table_previews": table_previews,
                "reflections": self._reflections(),
                "log_tail": _tail(d / "run.log"), "summary_md": summary, "files": files,
                "looks": [x for x in self._looks() if x["exp"] == meta["id"]]}

    def research(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for kind in records.KINDS:
            if kind in ("finding", "pain"):
                continue  # only the curated wall exposes these, never raw/dismissed records
            rows = []
            for r in records.list_records(self.project, kind):
                if r.get("_withdrawn"):
                    r.pop("_path", None)
                rows.append({k: v for k, v in r.items() if not str(k).startswith("_") or k == "_path"})
            out[kind] = rows
        lit = []
        try:
            from ..lit import search as SR

            for l in SR.list_logs(self.project):
                lit.append({k: l.get(k) for k in ("id", "title", "route", "abstraction", "n_results", "picked",
                                                   "screened", "created", "_dir")})
            cov = SR.coverage(self.project).as_dict()
        except Exception as exc:  # literature is optional for the dashboard
            cov = {"passed": False, "items": [{"level": "WARN", "msg": str(exc)}]}
        out["method_chain"] = self._method_chain()
        out["lit"] = lit
        out["lit_coverage"] = cov
        out["cards"] = read_json(self.project / "research" / "lit" / "cards.json", []) or []
        return out

    def trail(self, rid: str) -> Dict[str, Any]:
        return status.trail(self.project, rid)

    def thoughts(self) -> List[Dict[str, Any]]:
        """Small, opt-in list for the organizer, including items in the recycle bin."""
        rows = []
        for kind in records.THOUGHT_KINDS:
            for row in records.list_records(self.project, kind, include_deleted=True):
                if row.get("status") == "malformed":
                    continue
                rows.append(dict(id=row["id"], kind=kind, title=row.get("title"), status=row.get("status"),
                                 created=row.get("created"), author=row.get("author"),
                                 proposed_by=row.get("proposed_by", "unknown"), deleted_at=row.get("_deleted_at")))
        for note in notes.list_notes(self.project, include_deleted=True):
            if not note["deleted"] and note["type"] not in ("idea", "question"):
                continue
            rows.append(dict(id=note["id"], kind="note", note_type=note["type"], title=note["text"],
                             created=note["created"], author=note["by"],
                             proposed_by=note.get("proposed_by", "unknown"),
                             deleted_at=note.get("deleted_at") or (note["updated"] if note["deleted"] else None)))
        return sorted(rows, key=lambda row: str(row.get("deleted_at") or row.get("created") or ""), reverse=True)

    def handoffs(self, limit: int = 100) -> List[Dict[str, Any]]:
        d = self.project / ".research" / "handoffs"
        out = []
        hidden = collection.filed(self.project)
        if d.is_dir():
            for h in sorted(d.iterdir(), reverse=True):
                if len(out) >= limit:
                    break
                if h.name in hidden:
                    continue
                meta = read_json(h / "meta.json", {}) or {}
                out.append({k: meta.get(k) for k in ("tier", "persona", "model", "effort", "access", "purpose", "task",
                                                     "caller", "status", "started", "duration_sec", "error",
                                                     "scope_violations", "changed_files", "thread_id")})
                out[-1]["id"] = h.name
        return out

    def notes(self, include_deleted: bool = False) -> Dict[str, Any]:
        return {"types": notes.TYPES, "notes": notes.list_notes(self.project, include_deleted=include_deleted),
                "directions": notes.directions(self.project)}

    def timeline(self, limit: int = 300) -> List[Dict[str, Any]]:
        return timeline.events(self.project, limit=limit)

    def milestones(self, limit: int = 150, include_infra: bool = False) -> Dict[str, Any]:
        return timeline.milestones(self.project, limit=limit, include_infra=include_infra)

    def dispatches(self) -> Dict[str, Any]:
        all_tasks = records.list_records(self.project, "task")
        exps = self._exps()
        exp_by_task: Dict[str, List[Dict[str, Any]]] = {}
        for e in exps:
            hv = ledger.human_view(self.project, e)
            concl = e.get("conclusion") if isinstance(e.get("conclusion"), dict) else {}
            brief = {
                "id": e["id"], "title": hv["display"].get("title") or e.get("title"), "status": e.get("status"),
                "verdict": concl.get("verdict"), "takeaway": hv["takeaway"],
                "headlines": hv["headline_values"], "run_title": e.get("title"),
                "how": hv.get("how_brief") or "", "expect": (e.get("expectation") or {}).get("text") or "",
            }
            if e.get("task"):
                exp_by_task.setdefault(str(e["task"]), []).append(brief)
        dispatched = []
        ai_tasks = []
        for t in reversed(all_tasks):
            disp = t.get("dispatch") if isinstance(t.get("dispatch"), dict) else None
            plan = t.get("human_plan") or (disp.get("plan") if disp else None)
            item = {
                "id": t["id"],
                "title": t.get("title"),
                "status": t.get("status"),
                "owner": t.get("owner"),
                "proposed_by": t.get("proposed_by") or ("human" if disp else "ai"),
                "write_scope": as_list(t.get("write_scope")),
                "acceptance": as_list(t.get("acceptance")),
                "related": as_list(t.get("related")),
                "created": t.get("created"),
                "updated": t.get("updated"),
                "approved_by": t.get("approved_by"),
                "approved_at": t.get("approved_at"),
                "dispatch": disp,
                "human_plan": plan,
                "review_version": records.review_version(t),
                "briefing": briefing.card(self.project, t),
                "delivery": t["delivery"] if isinstance(t.get("delivery"),str) and t.get("status") in ("review","done") else "",
                "experiments": exp_by_task.get(t["id"], []),
                "withdrawn": bool(t.get("_withdrawn")),
                "_path": None if t.get("_withdrawn") else t.get("_path"),
            }
            if disp and disp.get("is_dispatch"):
                dispatched.append(item)
            else:
                ai_tasks.append(item)
        result = {"dispatches": dispatched, "tasks": ai_tasks, "outlines": {}, "lines": [],
                  "consults": self._consults(), "looks": self._looks()}
        result["batons"] = relay.all_batons(self.project, result["consults"])
        for b in result["batons"].values():
            b.pop("message", None)  # long texts are fetched when the researcher copies them
        result["relay_default"] = consult.default_channel(self.project)
        result["channels"] = consult.CHANNELS
        result.update(self._reflections(exps, all_tasks, result["consults"]))
        # A pasted web reply can run to tens of thousands of characters of search log; the board
        # shows the plan. The full reply stays in the packet folder.
        result["consults"] = [dict(c, parsed=consult.slim(c.get("parsed"))) for c in result["consults"]
                              if c.get("mode") != "results"]
        by_id = {item["id"]: item for item in dispatched}
        try:
            for tree in outline.trees(self.project, all_tasks, exps):
                result["lines"].append(outline.overview(tree))
                for row in tree["rounds"]:
                    links = {}
                    for branch in row["branches"]:
                        for e in branch["experiments"]:
                            links.setdefault(e["id"], []).append(branch["key"])
                    result["outlines"][row["id"]] = {
                        "outline": {"goal": tree["goal"], "root": tree["root"],
                                    "branches": [{k: v for k, v in b.items() if k != "experiments"}
                                                 for b in row["branches"]]},
                        "links": links, "infra": row["infra"],
                        "unassigned": [e["id"] for e in row["unassigned"]],
                    }
                    item = by_id[row["id"]]
                    if row["withdrawn"] and row["selected"] is not None and item["human_plan"]:
                        # Keep the original signed plan on disk. Show only the surviving items.
                        plan = item["human_plan"]
                        review = dict(plan["review"], outline=result["outlines"][row["id"]]["outline"])
                        item["human_plan"] = dict(plan, review=review)
                        item["dispatch"] = dict(item["dispatch"], selected=row["selected"], plan=item["human_plan"])
        except RHError:
            result["outline_error"] = "问题索引待核，仍可查阅原始任务与实验。"
        return result

    def story(self, exp_id: str) -> Dict[str, Any]:
        return timeline.exp_story(self.project, exp_id)

    def _reflections(self, exps=None, tasks=None, packets=None):
        exps = self._exps() if exps is None else exps
        tasks = records.list_records(self.project, "task") if tasks is None else tasks
        active = outline._tasks(tasks)
        completed = {}
        for e in exps:
            if e.get("task") in active and gradients.eligible(e):
                completed.setdefault(e["task"], []).append(e["id"])
        results = [{k: c.get(k) for k in ("id", "line", "mode", "task", "advisor", "experiments", "analysis", "replied",
                                          "status", "channel", "corrections", "checks", "author_analysis", "first_analysis")}
                   for c in (self._consults() if packets is None else packets) if c.get("mode") == "results"]
        titles = {e["id"]: collection.reader_view(self.project, e, {})["display"].get("title") or e["title"]
                  for e in exps if gradients.eligible(e) and e.get("task") in completed}
        for c in results:
            c["titles"] = {eid: titles.get(eid, "") for eid in c["experiments"]}
        rows = gradients.entries(self.project, tasks=tasks, exps=exps, packets=results)
        for row in rows:
            row["title"] = titles.get(row["exp"], "")
        return {"completed": completed, "result_packets": results, "gradients": rows}

    def _consults(self) -> List[Dict[str, Any]]:
        try:
            return consult.list_consults(self.project)
        except RHError:
            return []

    def _looks(self, open_only: bool = False) -> List[Dict[str, Any]]:
        try:
            return looks.list_looks(self.project, open_only=open_only)
        except RHError:
            return []

    def consults(self) -> List[Dict[str, Any]]:
        return self._consults()

    def consult(self, cid: str) -> Dict[str, Any]:
        return consult.detail(self.project, cid)

    def relay(self, cid: str = "", version: str = "") -> Dict[str, Any]:
        if cid:
            return relay.for_copy(self.project, cid, version)
        return {"author": consult.default_channel(self.project), "channels": consult.CHANNELS,
                "active": relay.active(self.project), "hub": hub.status(self.project)}

    def looks(self) -> List[Dict[str, Any]]:
        return self._looks()

    def line_story(self, root: str) -> Dict[str, Any]:
        if not re.fullmatch(r"T\d{3,}", root):
            raise RHError("主线编号形如 T001")
        return linestory.line(self.project, root)

    def web(self) -> Dict[str, Any]:
        return {**library.hub(self.project), "auto_keep_top": venues.auto_keep_top(self.project),
                "modes": {k: v["label"] for k, v in webresearch.MODES.items()},
                "packets": webresearch.list_packets(self.project), "reading": webresearch.reading_list(self.project)}

    def web_packet(self, pid: str) -> Dict[str, Any]:
        pd = webresearch.find_packet(self.project, pid)
        meta = read_json(pd / "packet.json", {}) or {}

        def txt(name: str) -> str:
            f = pd / name
            return f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""

        return {"meta": meta, "dir": str(pd.relative_to(self.project)), "readme": txt("README.md"),
                "prompt": txt("PROMPT.md"), "full": txt("FULL_PROMPT.md"), "reply": txt("reply.md"),
                "suspects": txt("SUSPECTS.md")}

    def atlas(self) -> Dict[str, Any]:
        from ..atlas import store as AS

        db = AS.home() / "atlas.db"
        if not db.is_file():
            return {"exists": False, "hint": "资产库还没建：对 Codex 说“按 docs/ATLAS_PLAYBOOK.md 建资产库”"}
        with AS.Atlas(read_only=True) as at:
            cov = at.coverage(years=AS.DEFAULT_YEARS + [AS.CURRENT_YEAR])
        return dict(cov, exists=True)

    def file(self, relpath: str) -> Tuple[bytes, str]:
        if not relpath or "\x00" in relpath:
            raise PermissionError("bad path")
        target = (self.project / relpath).resolve()
        allowed = False
        for root in READABLE_ROOTS:
            base = (self.project / root).resolve()
            try:
                target.relative_to(base)
                allowed = True
                break
            except ValueError:
                continue
        if not allowed or not target.is_file() or records.restricted_file(self.project, target):
            raise PermissionError("not readable: %s" % relpath)
        if target.stat().st_size > MAX_FILE:
            raise PermissionError("file too large (> %d MB)" % (MAX_FILE // 1024 // 1024))
        ctype = mimetypes.guess_type(str(target))[0] or "text/plain"
        if ctype.startswith("text/") or ctype in ("application/json", "application/x-yaml") or target.suffix in (
                ".md", ".log", ".yaml", ".yml", ".jsonl", ".txt", ".py", ".sh", ".mmd", ".csv", ".toml", ".cfg"):
            ctype = "text/plain; charset=utf-8"
        elif not ctype.startswith("image/"):
            ctype = "application/octet-stream"
        return target.read_bytes(), ctype


class Writes:
    """The human write channel. Every write names the acting person as 'human' and via='dashboard'."""

    def __init__(self, project: Path):
        self.project = Path(project).resolve()

    def dispatch(self, path: str, body: Dict[str, Any], client: str) -> Dict[str, Any]:
        p = self.project
        parts = [x for x in path.split("/") if x]  # api, ...
        if path == "/api/collection/experiments":
            return collection.change_experiments(p, body.get("ids"), body.get("op"),
                      confirm=body.get("confirm"),source=body.get("source"),keep_protected=True)
        if path == "/api/collection/records":
            return collection.file_items(p, body.get("ids"), body.get("op"))
        if path == "/api/collection/summary":
            return collection.edit_summary(p, body.get("id"), body.get("fields"))
        if path == "/api/thoughts":
            return records.curate(p, body.get("ids"), body.get("op"), body.get("origin"))
        if path == "/api/lit/add":
            return intake.add(p,str(body.get("target") or ""),body.get("tier","auto"),
                              body.get("focus","domain_data"),body.get("code"),body.get("note"),via="dashboard")
        if path == "/api/lit/triage":
            return library.decide(p,body.get("key"),body.get("tier"),body.get("focus","domain_data"),
                                  body.get("op"),via="dashboard")
        if parts[:2] == ["api", "notes"] and len(parts) == 2:
            about = [str(x) for x in as_list(body.get("about"))]
            return notes.add(p, str(body.get("text") or ""), str(body.get("type") or "note"), about,
                             str(body.get("why") or ""), via="dashboard", by="human")
        if parts[:2] == ["api", "notes"] and len(parts) == 3:
            op = str(body.get("op") or "")
            about = [str(x) for x in as_list(body.get("about"))] if "about" in body else None
            return notes.change(p, parts[2], op, body.get("text"), body.get("type"), about, via="dashboard", by="human",
                                direction_confirmed=body.get("direction_confirmed") is True)
        if parts == ["api", "direction"]:
            about = [str(x) for x in as_list(body.get("about"))]
            return notes.add(p, str(body.get("text") or ""), "direction", about, str(body.get("why") or ""),
                             via="dashboard", by="human")
        if path == "/api/curate":
            return findings.curate(p, body.get("id"), body.get("op"), body.get("text", ""),
                                   via="dashboard", client=client)
        if path == "/api/constraints":
            return constraints.add(p, body.get("text"), body.get("kind", "other"),
                                   public=body.get("public", True), source=body.get("source", ""),
                                   by="human", via="dashboard")
        if path.startswith("/api/constraints/") and path.endswith("/retire"):
            if not re.fullmatch(r"/api/constraints/C[1-9]\d*/retire", path):
                raise RHError("约束编号无效")
            return constraints.retire(p, parts[2], body.get("reason"), via="dashboard")
        if path == "/api/dispatch":
            return records.create_dispatch(
                p, str(body.get("prompt") or ""),
                title=body.get("title"),
                mode=str(body.get("mode") or "plan_first"),
                root=body.get("root") or None,
                assignee=str(body.get("assignee") or "auto"),
                budget_hint=str(body.get("budget_hint") or ""),
                about=[str(x) for x in as_list(body.get("about"))],
                by="human", via="dashboard",
            )
        if len(parts) == 4 and parts[1] == "tasks" and parts[3] == "approve":
            meta, _, _ = records.load(p, parts[2])
            if meta.get("status") not in ("todo", "blocked"):
                raise RHError("%s 当前状态是 %s，不需要批准" % (parts[2], meta.get("status")))
            return records.approve_task(p, parts[2], body.get("note"), by="human", via="dashboard",
                                        client=client, version=body.get("review_version"), selected=body.get("selected"))
        if len(parts) == 4 and parts[1] == "tasks" and parts[3] == "feedback":
            return records.feedback_task(p, parts[2], str(body.get("text") or ""), by="human", via="dashboard")
        if len(parts) == 4 and parts[1] == "tasks" and parts[3] == "skip":
            return records.complete_task(p, parts[2], by="human", via="dashboard",
                                         skip_version=body.get("review_version") or "")
        if len(parts) == 4 and parts[1] == "tasks" and parts[3] == "complete":
            return records.complete_task(p, parts[2], body.get("note"), by="human", via="dashboard")
        if len(parts) == 4 and parts[1] == "decisions" and parts[3] == "resolve":
            return records.resolve_decision(p, parts[2], str(body.get("option") or ""), body.get("note"),
                                            by="human", via="dashboard", client=client)
        if parts == ["api", "consult", "build"]:
            built = consult.build(p, str(body.get("task") or ""), extra=str(body.get("extra") or ""),
                                  advisor=str(body.get("advisor") or ""), via="dashboard", results=body.get("results") is True,
                                  to=str(body.get("to") or ""), push=False)
            if hub.load(p):
                hub.after_in_background(p, "%s 交给%s" % (built["id"], built["advisor"]))
                built["hub"] = "正在后台推送到公开仓库，稍等几十秒再让执笔方读仓库"
            return built
        if parts == ["api", "relay", "author"]:
            return {"author": consult.set_default_channel(p, str(body.get("channel") or ""))}
        if len(parts) == 4 and parts[1] == "relay" and parts[3] == "to":
            consult.reroute(p, parts[2], str(body.get("channel") or ""))
            return relay.baton(p, parts[2])
        if parts == ["api", "gradients"]:
            return gradients.record(p, body.get("subject"), body.get("text", ""), body.get("request") is True, human=True)
        if len(parts) == 4 and parts[1] == "consult" and parts[3] == "reply":
            return consult.save_reply(p, parts[2], str(body.get("text") or ""), via="dashboard")
        if len(parts) == 4 and parts[1] == "looks" and parts[3] == "answer":
            return looks.answer(p, parts[2], str(body.get("choice") or ""), str(body.get("text") or ""),
                                via="dashboard")
        if len(parts) == 4 and parts[1] == "web" and parts[3] == "reply":
            return webresearch.save_reply(p, parts[2], str(body.get("text") or ""), via="dashboard")
        if parts == ["api", "web", "build"]:
            return webresearch.build(p, str(body.get("mode") or "survey"), str(body.get("topic") or "").strip() or "未命名",
                                     [str(x) for x in as_list(body.get("papers"))], body.get("idea") or None,
                                     None, str(body.get("years") or ""), str(body.get("extra") or ""), body.get("tracks"))
        if parts == ["api", "reading", "mark"]:
            return webresearch.mark(p, str(body.get("key") or body.get("title") or ""), str(body.get("state") or ""),
                                    str(body.get("note") or ""))
        raise PermissionError("unknown write endpoint")


def make_handler(views: Views, writes: Optional[Writes] = None, token: str = "", bound: Tuple[str, int] = ("127.0.0.1", 0)):
    class Handler(BaseHTTPRequestHandler):
        server_version = "rh-dashboard/%s" % __version__

        def log_message(self, fmt: str, *args: Any) -> None:  # keep the terminal quiet
            if os.environ.get("RH_DASH_VERBOSE"):
                sys.stderr.write("[dash] " + fmt % args + "\n")

        def _send(self, code: int, body: bytes, ctype: str, sandbox=False) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "sandbox allow-scripts; default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none'; base-uri 'none'"
                             if sandbox else "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, data: Any, code: int = 200) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8")

        def do_HEAD(self) -> None:
            self.do_GET()

        def do_GET(self) -> None:
            u = urllib.parse.urlparse(self.path)
            path = urllib.parse.unquote(u.path)
            q = urllib.parse.parse_qs(u.query)
            try:
                if path in ("/", "/index.html"):
                    page = (STATIC / "index.html").read_text(encoding="utf-8")
                    page = page.replace('content="__RH_TOKEN__"', 'content="%s"' % (token if writes else ""), 1)
                    self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
                elif path in ("/reader.css", "/reader.js"):
                    self._send(200, (STATIC / path[1:]).read_bytes(),
                               "text/css; charset=utf-8" if path.endswith(".css") else "text/javascript; charset=utf-8")
                elif path == "/api/collection/bin":
                    self._json(collection.recycled_experiments(views.project))
                elif path == "/api/collection/records":
                    self._json(collection.catalog(views.project))
                elif path.startswith("/reports/"):
                    # Only registered aggregate reports, in a unique origin with network disabled.
                    if not re.fullmatch(r"/reports/EXP-[0-9]{3,}", path):
                        raise PermissionError("报告编号不正确")
                    m = ledger.load_meta(views.project, path.split("/")[-1])
                    report = ledger.human_view(views.project, m)["display"].get("report")
                    if not report or (views.project / report).resolve() != views.project / report:
                        raise PermissionError("未登记此报告")
                    data, _ = views.file(report)
                    self._send(200, data, "text/html; charset=utf-8", sandbox=True)
                elif path == "/api/guide":
                    self._json((DOCS / "USER_GUIDE.md").read_text(encoding="utf-8"))
                elif path == "/guide-preview.png":
                    self._send(200, (DOCS / "images/inquiry-demo.png").read_bytes(), "image/png")
                elif path == "/api/brief":
                    to = q.get("to", ["codex"])[0]
                    if to not in ("agy", "codex"):
                        raise RHError("未知的交接对象")
                    about = as_list(q.get("about", [""])[0])
                    self._json({"text": inquiry.handoff(views.project, to, "【委托目标】", about)})
                elif path == "/api/questions":
                    self._json(inquiry.threads(views.project))
                elif path == "/api/thoughts":
                    self._json(views.thoughts())
                elif path == "/api/notes":
                    self._json(views.notes(include_deleted=bool(q.get("all"))))
                elif path == "/api/timeline":
                    self._json(views.timeline(int((q.get("limit") or ["300"])[0])))
                elif path == "/api/milestones":
                    self._json(views.milestones(int((q.get("limit") or ["150"])[0]),
                                                include_infra=bool(q.get("infra") and q["infra"][0] not in ("0", ""))))
                elif path == "/api/dispatches":
                    self._json(views.dispatches())
                elif path == "/api/reflections":
                    self._json(views._reflections())
                elif path == "/api/consults":
                    self._json(views.consults())
                elif path == "/api/relay":
                    self._json(views.relay())
                elif path.startswith("/api/relay/"):
                    self._json(views.relay(path.rsplit("/", 1)[-1], q.get("version", [""])[0]))
                elif path.startswith("/api/consult/"):
                    self._json(views.consult(path.rsplit("/", 1)[-1]))
                elif path == "/api/looks":
                    self._json(views.looks())
                elif path.startswith("/api/linestory/"):
                    self._json(views.line_story(path.rsplit("/", 1)[-1]))
                elif path.startswith("/api/story/"):
                    self._json(views.story(path.rsplit("/", 1)[-1]))
                elif path == "/api/lit/hub":
                    self._json(library.hub(views.project))
                elif path == "/api/web":
                    self._json(views.web())
                elif path.startswith("/api/web/"):
                    self._json(views.web_packet(path.rsplit("/", 1)[-1]))
                elif path == "/api/atlas":
                    self._json(views.atlas())
                elif path == "/api/summary":
                    self._json(views.summary())
                elif path == "/api/experiments":
                    self._json(views.experiments())
                elif path.startswith("/api/experiments/"):
                    self._json(views.experiment(path.rsplit("/", 1)[-1]))
                elif path == "/api/research":
                    self._json(views.research())
                elif path.startswith("/api/trail/"):
                    self._json(views.trail(path.rsplit("/", 1)[-1]))
                elif path == "/api/handoffs":
                    self._json(views.handoffs())
                elif path == "/api/findings":
                    self._json(views.findings_view())
                elif path == "/api/constraints":
                    self._json(views.constraints_view())
                elif path == "/api/file":
                    body, ctype = views.file((q.get("path") or [""])[0])
                    self._send(200, body, ctype)
                elif path == "/api/health":
                    self._json({"ok": True, "version": __version__, "writable": bool(writes)})
                else:
                    self._json({"error": "not found"}, 404)
            except PermissionError as exc:
                self._json({"error": str(exc)}, 403)
            except RHError as exc:
                self._json({"error": str(exc)}, 404)
            except Exception as exc:  # never crash the server on one bad record
                self._json({"error": "处理失败，请核查记录或联系维护者"}, 500)

        def _refuse(self) -> None:
            self._json({"error": "method not allowed"}, HTTPStatus.METHOD_NOT_ALLOWED)

        do_PUT = do_DELETE = do_PATCH = _refuse

        def _write_allowed(self) -> Optional[str]:
            if writes is None:
                return "dashboard is read-only (started with --read-only or not bound to loopback)"
            host_hdr = (self.headers.get("Host") or "").strip().lower()
            port = bound[1]
            ok_hosts = {"%s:%d" % (h, port) for h in ("127.0.0.1", "localhost", "[::1]")}
            if host_hdr not in ok_hosts:
                return "bad Host header"
            origin = self.headers.get("Origin")
            if origin and origin.lower() not in {"http://" + h for h in ok_hosts}:
                return "cross-origin write refused"
            sfs = self.headers.get("Sec-Fetch-Site")
            if sfs and sfs not in ("same-origin", "none"):
                return "cross-site write refused"
            if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                return "Content-Type must be application/json"
            if not hmac.compare_digest(self.headers.get("X-RH-Token") or "", token):
                return "missing or wrong dashboard token (reload the page)"
            return None

        def do_POST(self) -> None:
            why = self._write_allowed()
            if why:
                self._json({"error": why}, 403)
                return
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY:
                self._json({"error": "body too large"}, 413)
                return
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                if not isinstance(body, dict):
                    raise ValueError("body must be an object")
            except (ValueError, UnicodeDecodeError) as exc:
                self._json({"error": "bad JSON: %s" % exc}, 400)
                return
            path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
            try:
                self._json({"ok": True, "result": writes.dispatch(path, body, self.headers.get("User-Agent") or "")})
            except PermissionError as exc:
                self._json({"error": str(exc)}, 404)
            except RHError as exc:
                self._json({"error": str(exc)}, 400)
            except Exception as exc:
                self._json({"error": "处理失败，请核查记录或联系维护者"}, 500)

    return Handler


def serve(project: Path, host: str = "127.0.0.1", port: int = 8765, read_only: bool = False) -> ThreadingHTTPServer:
    """Bind first (port 0 picks a free port), then build the handler with the real port for Host checks."""
    holder: Dict[str, Any] = {}

    class _Lazy(BaseHTTPRequestHandler):
        def __new__(cls, *a: Any, **k: Any):  # type: ignore[misc]
            return holder["h"](*a, **k)

    httpd = ThreadingHTTPServer((host, port), _Lazy)
    httpd.daemon_threads = True
    writable = not read_only and host in LOOPBACK and os.environ.get("RH_DASH_READONLY") != "1"
    token = secrets.token_urlsafe(24)
    holder["h"] = make_handler(Views(project), Writes(project) if writable else None, token,
                               (host, httpd.server_address[1]))
    httpd.rh_token = token  # type: ignore[attr-defined]
    httpd.rh_writable = writable  # type: ignore[attr-defined]
    return httpd


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="rh dash", description="研究看板（stdlib，无需 Node/Docker/数据库）")
    p.add_argument("--project")
    p.add_argument("--host", default="127.0.0.1", help="默认只监听本机；远程服务器请用 ssh -L 端口转发")
    p.add_argument("--port", type=int, default=int(os.environ.get("RH_DASH_PORT", "8765")))
    p.add_argument("--check", action="store_true", help="启动、自检一次 API 后退出（doctor 用）")
    p.add_argument("--read-only", action="store_true", help="禁用写入（笔记、批准、拍板等全部关闭）")
    args = p.parse_args(argv)
    try:
        project = find_project(Path(args.project) if args.project else None)
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    try:
        httpd = serve(project, args.host, args.port, args.read_only)
    except OSError as exc:
        print("error: cannot bind %s:%d (%s)；换一个端口：rh dash --port 8766" % (args.host, args.port, exc), file=sys.stderr)
        return 3
    port = httpd.server_address[1]
    if args.check:
        import threading
        import urllib.request

        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                    "http://127.0.0.1:%d/api/summary" % port, timeout=10) as r:
                ok = r.status == 200 and "stages" in json.loads(r.read().decode("utf-8"))
        except Exception as exc:
            print("dashboard self-test failed: %s" % exc, file=sys.stderr)
            ok = False
        httpd.shutdown()
        httpd.server_close()
        print("dashboard self-test: %s (port %d)" % ("ok" if ok else "FAILED", port))
        return 0 if ok else 1
    mode = "可写：笔记/批准/拍板/网页调研回复" if getattr(httpd, "rh_writable", False) else "只读"
    print("看板：http://%s:%d  （%s；Ctrl-C 退出）" % (args.host, port, mode))
    if args.host in ("127.0.0.1", "localhost"):
        print("远程服务器上运行时，在本机执行：ssh -L %d:127.0.0.1:%d <服务器>  然后浏览器打开上面的地址" % (port, port))
    else:
        print("⚠️ 已监听 %s：此时看板强制只读、无鉴权，请只在可信网络中使用" % args.host)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
