"""The dashboard: a local web page for the researcher.

Read endpoints are open on the bound address.  Write endpoints (approve, pick a direction,
answer Codex, keep a lead, bin, dataset verdicts, start a round) need the per-start token, a JSON body and a
loopback Host/Origin.  The token is printed only in the terminal that ran `lab dash` (as ?t=… in
the link) and is never served in the page, so an assistant fetching the page can't approve.
Bound to anything other than loopback, or started by an assistant, the dashboard is read-only.
"""
from __future__ import annotations

import json
import mimetypes
import secrets
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import unquote, urlparse

from ..core import P, LabError, now, read_text, running_under_agent, write_json
from .. import board, data, lines, rounds

STATIC = Path(__file__).resolve().parent / "static"
LOOPBACK = ("127.0.0.1", "localhost", "::1", "[::1]")


class App:
    def __init__(self, p: P, readonly: bool):
        self.p = p
        self.readonly = readonly
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()

    # ── reads ──
    def get(self, path: str) -> Tuple[int, Any]:
        p = self.p
        parts = [unquote(x) for x in path.strip("/").split("/")]
        if parts[:2] == ["api", "overview"]:
            o = board.overview(p)
            o["readonly"] = self.readonly
            return 200, o
        if parts[:2] == ["api", "round"] and len(parts) == 3:
            return 200, board.round_detail(p, parts[2])
        if parts[:2] == ["api", "dataset"] and len(parts) == 3:
            for n in data.notes(p):
                if n["slug"] == parts[2]:
                    return 200, n
            return 404, {"error": "没有这个数据集"}
        if parts[:2] == ["api", "lines"]:
            return 200, {"lines": [r for r in lines.all_lines(p) if r.get("level") in ("star", "keep")]}
        if parts[:2] == ["api", "capacity"]:
            from ..sync import capacity
            return 200, capacity(p)
        return 404, {"error": "not found"}

    # ── writes (researcher only) ──
    def post(self, path: str, body: Dict[str, Any]) -> Tuple[int, Any]:
        p = self.p
        with self.lock:
            if path == "/api/approve":
                decisions = {k: (v[0], v[1] if len(v) > 1 else "") for k, v in (body.get("decisions") or {}).items()}
                rounds.decide(p, body["round"], decisions, via="dashboard", displayed=body.get("displayed"))
                return 200, {"ok": True, "stage": rounds.stage(p, rounds.norm_round(body["round"]))}
            if path == "/api/pick":
                rid = rounds.norm_round(body["round"])
                d = p.round_dir(rid)
                write_json(d / "choice.json", {"pick": str(body["choice"]).upper(), "note": body.get("note", ""),
                                               "at": now(), "via": "dashboard"})
                return 200, {"ok": True, "stage": rounds.stage(p, rid)}
            if path == "/api/keep":
                row = lines.keep(p, body["round"], body["obs"], body["level"], body.get("why", ""), via="dashboard")
                return 200, {"ok": True, "line": row}
            if path == "/api/trash":
                if body.get("exp"):
                    rounds.trash_exp(p, body["round"], body["exp"], body.get("why", ""))
                else:
                    rounds.trash_round(p, body["round"], body.get("why", ""))
                return 200, {"ok": True}
            if path == "/api/restore":
                rounds.restore_round(p, body["round"])
                return 200, {"ok": True}
            if path == "/api/verdict":
                entry = data.set_verdict(p, body["slug"], body["task"], bool(body["ok"]), body.get("why", ""),
                                         via="dashboard")
                return 200, {"ok": True, "entry": entry}
            if path == "/api/answer":
                row = rounds.answer(p, body["round"], body["exp"], body.get("answer", ""), via="dashboard")
                return 200, {"ok": True, "answer": row, "stage": rounds.stage(p, rounds.norm_round(body["round"]))}
            if path == "/api/new":
                rid = rounds.new_round(p, body.get("words", ""), who="研究员（看板）", from_lead=body.get("from") or "")
                return 200, {"ok": True, "round": rid, "stage": rounds.stage(p, rid)}
        return 404, {"error": "not found"}


def make_handler(app: App):
    class H(BaseHTTPRequestHandler):
        server_version = "lab-dashboard"

        def log_message(self, fmt, *args):  # quiet
            pass

        def _send(self, code: int, payload: Any, ctype: str = "application/json; charset=utf-8") -> None:
            raw = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):  # noqa: N802
            url = urlparse(self.path)
            path = url.path
            try:
                if path in ("/", "/index.html"):
                    html = read_text(STATIC / "index.html")  # never contains the token
                    return self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")
                if path.startswith("/static/"):
                    f = (STATIC / path[len("/static/"):]).resolve()
                    if STATIC not in f.parents or not f.is_file():
                        return self._send(404, {"error": "not found"})
                    ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
                    if ctype.startswith("text/") or ctype.endswith("javascript"):
                        ctype += "; charset=utf-8"
                    return self._send(200, f.read_bytes(), ctype)
                if path.startswith("/api/sample/"):
                    _, _, _, slug, name = path.split("/", 4)
                    f = data.sample_path(app.p, unquote(slug), unquote(name))
                    return self._send(200, f.read_bytes(), mimetypes.guess_type(str(f))[0] or "image/png")
                code, payload = app.get(path)
                return self._send(code, payload)
            except LabError as exc:
                return self._send(400, {"error": str(exc)})
            except Exception as exc:  # keep the page alive; show the problem
                return self._send(500, {"error": "%s: %s" % (type(exc).__name__, exc)})

        def do_POST(self):  # noqa: N802
            if app.readonly:
                return self._send(403, {"error": "看板是只读模式"})
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            origin = self.headers.get("Origin") or ""
            if host not in LOOPBACK or (origin and urlparse(origin).hostname not in LOOPBACK):
                return self._send(403, {"error": "只接受本机来的请求"})
            if self.headers.get("X-Lab-Token") != app.token:
                return self._send(403, {"error": "令牌不对：请刷新看板页面"})
            if "application/json" not in (self.headers.get("Content-Type") or ""):
                return self._send(415, {"error": "需要 JSON"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                code, payload = app.post(urlparse(self.path).path, body)
                return self._send(code, payload)
            except LabError as exc:
                return self._send(400, {"error": str(exc)})
            except (KeyError, ValueError, TypeError) as exc:
                return self._send(400, {"error": "请求不完整：%s" % exc})

    return H


def build_server(p: P, host: str, port: int) -> Tuple[ThreadingHTTPServer, App]:
    # Started by an assistant, or reachable from other machines → look but don't touch.
    readonly = host not in LOOPBACK or running_under_agent()
    app = App(p, readonly)
    httpd = ThreadingHTTPServer((host, port), make_handler(app))
    return httpd, app


def serve(p: P, host: str = "127.0.0.1", port: int = 8765, open_browser: bool = False) -> None:
    try:
        httpd, app = build_server(p, host, port)
    except OSError as exc:
        raise LabError("端口 %d 用不了（%s）。换一个：lab dash --port 8766" % (port, exc))
    url = "http://%s:%d/" % ("127.0.0.1" if host in LOOPBACK else host, httpd.server_address[1])
    if not app.readonly:
        url += "?t=" + app.token
    print("看板：%s%s" % (url, "（只读）" if app.readonly else ""))
    print("在自己电脑上：ssh -L %d:127.0.0.1:%d <服务器>，然后浏览器打开上面这个完整链接。"
          "链接里的 t=… 是这次的批准口令，别发给别人，也别贴进和 AI 的对话。Ctrl-C 退出。"
          % (httpd.server_address[1], httpd.server_address[1]))
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n看板已关闭。", file=sys.stderr)
    finally:
        httpd.server_close()
