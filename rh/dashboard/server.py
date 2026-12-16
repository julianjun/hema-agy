"""Research dashboard: stdlib http.server + one static HTML file.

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
import hmac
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
from ..util import RHError, as_list, find_project, read_doc, read_json

STATIC = Path(__file__).resolve().parent / "static"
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

    def _exps(self) -> List[Dict[str, Any]]:
        out = []
        for m in ledger.list_exps(self.project):
            m["pid_state"] = _pid_state(m, self.project)
            out.append(m)
        return out

    # -- endpoints ---------------------------------------------------------
    def summary(self) -> Dict[str, Any]:
        st = status.compute(self.project, refresh=False)
        exps = self._exps()
        handoffs = self.handoffs(limit=200)
        attention: List[Dict[str, Any]] = []
        for d in st["open_decisions"]:
            attention.append({"kind": "decision", "level": "critical" if d.get("blocking") else "warning", "id": d["id"],
                              "title": d.get("question") or d.get("title"), "options": as_list(d.get("options")),
                              "recommendation": d.get("recommendation"), "path": d.get("_path"),
                              "action": "在下方选择选项拍板，或终端 rh decide resolve %s --option …" % d["id"]})
        for w in webresearch.list_packets(self.project):
            if w.get("status") == "ready":
                attention.append({"kind": "courier", "level": "warning", "id": w["id"], "title": w.get("title"),
                                  "action": "到「网页调研」复制提示词，交给 ChatGPT 网页版"})
            elif w.get("status") == "replied":
                attention.append({"kind": "ingest", "level": "warning", "id": w["id"], "title": w.get("title"),
                                  "action": "对 Agent 说：把 %s 入库（或 rh web ingest %s）" % (w["id"], w["id"])})
        for t in st["tasks"]:
            if t.get("status") == "todo" and t.get("owner", "").startswith(("codex", "agy")) and t.get("write_scope"):
                attention.append({"kind": "approval", "level": "warning", "id": t["id"], "title": t.get("title"),
                                  "owner": t.get("owner"), "write_scope": as_list(t.get("write_scope")),
                                  "acceptance": as_list(t.get("acceptance")),
                                  "action": "在下方点「批准」，或终端 rh task approve %s" % t["id"]})
            if t.get("status") == "review":
                attention.append({"kind": "review", "level": "warning", "id": t["id"], "title": t.get("title"),
                                  "action": "检查改动后 rh task set %s --status done" % t["id"]})
        for h in handoffs:
            if h.get("scope_violations"):
                attention.append({"kind": "violation", "level": "critical", "id": h["id"],
                                  "title": "%s 越界改动：%s" % (h.get("tier"), ", ".join(h["scope_violations"][:5])),
                                  "action": "git diff 检查；必要时 git checkout -- <文件>"})
        for e in exps:
            if e.get("pid_state") == "probably-lost":
                attention.append({"kind": "lost", "level": "serious", "id": e["id"], "title": e.get("title"),
                                  "action": "rh exp refresh %s" % e["id"]})
        for d in st["review_debt"]:
            attention.append({"kind": "debt", "level": "serious", "id": d["id"],
                              "title": "%s（结束 %sh 未复盘）" % (d.get("title"), d["age_hours"]),
                              "action": "rh exp close %s --verdict … --conclusion …" % d["id"]})
        order = {"critical": 0, "serious": 1, "warning": 2}
        attention.sort(key=lambda a: order.get(a["level"], 3))
        by_status: Dict[str, int] = {}
        for e in exps:
            by_status[e.get("status", "?")] = by_status.get(e.get("status", "?"), 0) + 1
        pm = self._project_meta()
        return {"version": __version__, "project": str(self.project), "title": st["title"],
                "meta": {k: pm.get(k) for k in ("task", "domain", "target_venues", "research_questions", "metrics", "datasets",
                                                "stage_mode", "current_direction", "rough_idea", "interests",
                                                "advisor_requirements", "graduation_requirements", "compute", "deadline")},
                "direction": st.get("direction"), "stage_mode": st.get("stage_mode"), "notes": st.get("notes"),
                "stages": st["stages"], "next": st["next"], "attention": attention, "baselines": st["baselines"],
                "counts": dict(st["counts"], **{"exp_" + k: v for k, v in by_status.items()}),
                "running": [{"id": e["id"], "title": e.get("title"), "started": e.get("started"),
                             "pid_state": e.get("pid_state")} for e in exps if e.get("status") == "running"]}

    def experiments(self) -> Dict[str, Any]:
        exps = self._exps()
        overrides = {str(k): str(v) for k, v in (self._project_meta().get("metric_directions") or {}).items()}
        metrics, slices = [], []
        rows = []
        for e in exps:
            m = e.get("metrics") or {}
            for k in (m.get("overall") or {}):
                if k not in metrics:
                    metrics.append(k)
            for s in (m.get("slices") or {}):
                if s not in slices:
                    slices.append(s)
            concl = e.get("conclusion") if isinstance(e.get("conclusion"), dict) else {}
            row = {k: e.get(k) for k in ("id", "title", "kind", "status", "hypothesis", "baseline", "compare_to",
                                         "created", "started", "ended", "owner", "tags", "pid_state", "purpose",
                                         "legacy_path")}
            row.update({"metrics": m, "verdict": concl.get("verdict"), "conclusion_text": concl.get("text")})
            rows.append(row)
        return {"metrics": metrics, "slices": slices,
                "directions": {k: metric_direction(k, overrides) for k in metrics}, "rows": rows}

    def experiment(self, exp_id: str) -> Dict[str, Any]:
        meta = ledger.load_meta(self.project, exp_id)
        d = self.project / meta["_dir"]
        files = []
        for p in sorted(d.rglob("*")):
            if p.is_file() and len(files) < 300:
                files.append({"path": str(p.relative_to(self.project)), "size": p.stat().st_size})
        summary = (d / "summary.md").read_text(encoding="utf-8", errors="replace") if (d / "summary.md").is_file() else ""
        meta["pid_state"] = _pid_state(meta, self.project)
        return {"meta": meta, "log_tail": _tail(d / "run.log"), "summary_md": summary, "files": files}

    def research(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for kind in ("obs", "hyp", "idea", "decision", "task"):
            rows = []
            for r in records.list_records(self.project, kind):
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
        out["lit"] = lit
        out["lit_coverage"] = cov
        out["cards"] = read_json(self.project / "research" / "lit" / "cards.json", []) or []
        return out

    def trail(self, rid: str) -> Dict[str, Any]:
        return status.trail(self.project, rid)

    def handoffs(self, limit: int = 100) -> List[Dict[str, Any]]:
        d = self.project / ".research" / "handoffs"
        out = []
        if d.is_dir():
            for h in sorted(d.iterdir(), reverse=True)[:limit]:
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

    def story(self, exp_id: str) -> Dict[str, Any]:
        return timeline.exp_story(self.project, exp_id)

    def web(self) -> Dict[str, Any]:
        return {"modes": {k: v["label"] for k, v in webresearch.MODES.items()},
                "packets": webresearch.list_packets(self.project), "reading": webresearch.reading_list(self.project)}

    def web_packet(self, pid: str) -> Dict[str, Any]:
        pd = webresearch.find_packet(self.project, pid)
        meta = read_json(pd / "packet.json", {}) or {}

        def txt(name: str) -> str:
            f = pd / name
            return f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""

        return {"meta": meta, "dir": str(pd.relative_to(self.project)), "readme": txt("README.md"),
                "prompt": txt("PROMPT.md"), "full": txt("FULL_PROMPT.md"), "reply": txt("reply.md")[:200000],
                "suspects": txt("SUSPECTS.md")}

    def atlas(self) -> Dict[str, Any]:
        from ..atlas import store as AS

        db = AS.home() / "atlas.db"
        if not db.is_file():
            return {"exists": False, "hint": "资产库还没建：对 Codex 说“按 docs/ATLAS_PLAYBOOK.md 建资产库”"}
        with AS.Atlas() as at:
            cov = at.coverage()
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
        if not allowed or not target.is_file():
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
        if parts[:2] == ["api", "notes"] and len(parts) == 2:
            about = [str(x) for x in as_list(body.get("about"))]
            return notes.add(p, str(body.get("text") or ""), str(body.get("type") or "note"), about,
                             str(body.get("why") or ""), via="dashboard", by="human")
        if parts[:2] == ["api", "notes"] and len(parts) == 3:
            op = str(body.get("op") or "")
            about = [str(x) for x in as_list(body.get("about"))] if "about" in body else None
            return notes.change(p, parts[2], op, body.get("text"), body.get("type"), about, via="dashboard", by="human")
        if parts == ["api", "direction"]:
            about = [str(x) for x in as_list(body.get("about"))]
            return notes.add(p, str(body.get("text") or ""), "direction", about, str(body.get("why") or ""),
                             via="dashboard", by="human")
        if len(parts) == 4 and parts[1] == "tasks" and parts[3] == "approve":
            meta, _, _ = records.load(p, parts[2])
            if meta.get("status") not in ("todo", "blocked"):
                raise RHError("%s 当前状态是 %s，不需要批准" % (parts[2], meta.get("status")))
            return records.approve_task(p, parts[2], body.get("note"), by="human", via="dashboard", client=client)
        if len(parts) == 4 and parts[1] == "decisions" and parts[3] == "resolve":
            return records.resolve_decision(p, parts[2], str(body.get("option") or ""), body.get("note"),
                                            by="human", via="dashboard", client=client)
        if len(parts) == 4 and parts[1] == "web" and parts[3] == "reply":
            return webresearch.save_reply(p, parts[2], str(body.get("text") or ""), via="dashboard")
        if parts == ["api", "web", "build"]:
            return webresearch.build(p, str(body.get("mode") or "survey"), str(body.get("topic") or "").strip() or "未命名",
                                     [str(x) for x in as_list(body.get("papers"))], body.get("idea") or None,
                                     None, str(body.get("years") or "2021–2025"), str(body.get("extra") or ""))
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

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'")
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
                elif path == "/api/notes":
                    self._json(views.notes(include_deleted=bool(q.get("all"))))
                elif path == "/api/timeline":
                    self._json(views.timeline(int((q.get("limit") or ["300"])[0])))
                elif path.startswith("/api/story/"):
                    self._json(views.story(path.rsplit("/", 1)[-1]))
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
                self._json({"error": "%s: %s" % (type(exc).__name__, exc)}, 500)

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
                self._json({"error": "%s: %s" % (type(exc).__name__, exc)}, 500)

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
    if args.check:
        import threading
        import urllib.request

        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            port = httpd.server_address[1]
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
    print("看板：http://%s:%d  （%s；Ctrl-C 退出）" % (args.host, httpd.server_address[1], mode))
    if args.host in ("127.0.0.1", "localhost"):
        print("远程服务器上运行时，在本机执行：ssh -L %d:127.0.0.1:%d <服务器>  然后浏览器打开上面的地址" % (args.port, args.port))
    else:
        print("⚠️ 已监听 %s：此时看板强制只读、无鉴权，请只在可信网络中使用" % args.host)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0
