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
import re
import secrets
import socket
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse, urlsplit

from ..core import P, LabError, now, running_under_agent, write_json
from .. import board, data, lines, media, rounds, system

STATIC = Path(__file__).resolve().parent / "static"
LOOPBACK = ("127.0.0.1", "localhost", "::1", "[::1]")


class App:
    def __init__(self, p: P, readonly: bool, readonly_reason: str = ""):
        self.p = p
        self.readonly = readonly
        self.readonly_reason = readonly_reason
        self.token = secrets.token_urlsafe(24)
        self.lock = threading.Lock()

    # ── reads ──
    def get(self, path: str) -> Tuple[int, Any]:
        p = self.p
        parts = [unquote(x) for x in path.strip("/").split("/")]
        if parts == ["api", "system"]:
            return 200, system.system_status(p)
        if parts == ["api", "overview"]:
            o = board.overview(p)
            o["dashboard_version"] = 2
            o["readonly"] = self.readonly
            o["readonly_reason"] = self.readonly_reason
            return 200, o
        if parts[:2] == ["api", "round"] and len(parts) == 3:
            return 200, board.round_detail(p, parts[2])
        if parts[:2] == ["api", "diagnostics"] and len(parts) == 3:
            directory = p.round_dir(parts[2], include_trash=True)
            return 200, media.diagnostics(p, directory.name)
        if parts[:2] == ["api", "dataset"] and len(parts) == 3:
            for n in data.notes(p):
                if n["slug"] == parts[2]:
                    return 200, n
            return 404, {"error": "没有这个数据集"}
        if parts == ["api", "lines"]:
            return 200, {"lines": [r for r in lines.all_lines(p) if r.get("level") in ("star", "keep")]}
        if parts == ["api", "capacity"]:
            from ..sync import capacity
            return 200, capacity(p)
        return 404, {"error": "not found"}

    # ── writes (researcher only) ──
    def post(self, path: str, body: Dict[str, Any]) -> Tuple[int, Any]:
        p = self.p
        if path == "/api/auth":
            return 200, {"ok": True}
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
                slug = body["slug"]
                if not isinstance(slug, str) or not slug or Path(slug).name != slug or not isinstance(body["ok"], bool):
                    raise LabError("数据集或判断无效")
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


def _is_loopback_host(raw_host: str) -> bool:
    try:
        if not raw_host or re.search(r"[\s/@?#\\]", raw_host) or raw_host.endswith(":"):
            return False
        parsed = urlparse("http://" + raw_host)
        return (parsed.hostname in ("127.0.0.1", "localhost", "::1")
                and parsed.port != 0 and not parsed.path
                and (not raw_host.startswith("[") or bool(re.fullmatch(r"\[::1\](?::[0-9]+)?", raw_host))))
    except ValueError:
        return False


def _local_origin(value: str) -> bool:
    scheme, _, authority = value.partition("://")
    return scheme in ("http", "https") and _is_loopback_host(authority)


class Server(ThreadingHTTPServer):
    daemon_threads = True


class IPv6Server(Server):
    address_family = socket.AF_INET6


def make_handler(app: App):
    class H(BaseHTTPRequestHandler):
        server_version = "lab-dashboard"
        timeout = 15

        def log_message(self, fmt, *args):
            pass  # Request URLs can contain the token.

        def _send(self, code: int, payload: Any, ctype: str = "application/json; charset=utf-8",
                  pages: Optional[int] = None) -> None:
            raw = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            if pages is not None:
                self.send_header("X-Page-Count", str(pages))
            if ctype.startswith("image/svg"):
                self.send_header("Content-Security-Policy", "sandbox; default-src 'none'; style-src 'unsafe-inline'")
            if ctype.startswith("text/html"):
                self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                 "img-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(raw)

        def _get(self):
            url = urlsplit(self.path)
            path = url.path
            if path in ("/", "/index.html"):
                return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path in ("/api/hematology.md", "/api/hematology.json"):
                ext = Path(path).suffix
                file = app.p.root / "research" / "datasets" / ("_Hematology_reference" + ext)
                if file.is_symlink() or not file.is_file() or app.p.root.resolve() not in file.resolve().parents:
                    raise FileNotFoundError
                mime = "application/json" if ext == ".json" else "text/plain"
                return self._send(200, file.read_bytes(), mime + "; charset=utf-8")
            if path.startswith("/static/"):
                file = (STATIC / path[len("/static/"):]).resolve()
                if STATIC not in file.parents or not file.is_file():
                    raise FileNotFoundError
                mime = mimetypes.guess_type(str(file))[0] or "application/octet-stream"
                return self._send(200, file.read_bytes(), mime + "; charset=utf-8")

            parts = [unquote(part) for part in path[1:].split("/")]
            query = parse_qs(url.query, max_num_fields=32)
            if parts[:2] == ["api", "round"] and len(parts) == 3 and query.get("reading") == ["1"]:
                return self._send(200, board.round_detail(app.p, parts[2], scan=False))
            if parts[:2] == ["api", "run-log"] and len(parts) == 5:
                tail = int(query.get("tail", ["200"])[0])
                return self._send(200, media.run_log(app.p, *parts[2:], tail))
            preview = False
            if parts[:2] == ["api", "sample"]:
                if len(parts) != 4 or Path(parts[3]).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
                    raise FileNotFoundError
                rel = ["runs", "_samples", *parts[2:]]
            elif parts[:2] == ["api", "artifact"]:
                rel = parts[2:]
                preview = query.get("preview") == ["1"]
            elif parts[:2] == ["api", "round"] and len(parts) == 5 and parts[3] in ("chart", "chart-preview"):
                if not re.fullmatch(r"R[0-9]+", parts[2]):
                    raise FileNotFoundError
                directory = app.p.round_dir(parts[2], include_trash=True)
                rel = [*directory.relative_to(app.p.root).parts, "charts", parts[4]]
                preview = parts[3] == "chart-preview"
            else:
                code, payload = app.get(path)
                return self._send(code, payload)
            file = media.artifact(app.p, rel)
            if preview and file.suffix.lower() == ".pdf":
                page = int(query.get("page", ["0"])[0])
                raw, count = media.preview(app.p, file, page)
                return self._send(200, raw, "image/png", count)
            mime = mimetypes.guess_type(str(file))[0] or "application/octet-stream"
            return self._send(200, file.read_bytes(), mime)

        def do_GET(self):
            try:
                self._get()
            except ConnectionError:
                pass
            except (OSError, RuntimeError):
                self._send(404, {"error": "文件不存在或不允许访问"})
            except (LabError, ValueError) as exc:
                self._send(400, {"error": str(exc)})
            except Exception as exc:
                self._send(500, {"error": "%s: %s" % (type(exc).__name__, exc)})

        def do_POST(self):
            if app.readonly:
                return self._send(403, {"error": "看板是只读模式"})
            hosts = self.headers.get_all("Host", [])
            origins = self.headers.get_all("Origin", [])
            if (len(hosts) != 1 or not _is_loopback_host(hosts[0])
                    or len(origins) > 1 or (origins and not _local_origin(origins[0]))):
                return self._send(403, {"error": "只接受本机来的请求"})
            token = self.headers.get("X-Lab-Token", "")
            if not token.isascii() or not secrets.compare_digest(token, app.token):
                return self._send(403, {"error": "口令失效，请粘贴当前终端的口令"})
            if self.headers.get_content_type() != "application/json":
                return self._send(415, {"error": "需要 JSON"})
            try:
                lengths = self.headers.get_all("Content-Length", [])
                if len(lengths) != 1 or not re.fullmatch("[0-9]+", lengths[0]) or "Transfer-Encoding" in self.headers:
                    return self._send(400, {"error": "请求长度无效"})
                n = int(lengths[0])
                if n > 2 * 1024 * 1024:
                    return self._send(413, {"error": "请求超过 2 MiB"})
                raw = self.rfile.read(n)
                body = json.loads(raw.decode("utf-8") or "{}")
                if len(raw) != n or not isinstance(body, dict):
                    return self._send(400, {"error": "需要完整的 JSON 对象"})
                code, payload = app.post(urlsplit(self.path).path, body)
                return self._send(code, payload)
            except LabError as exc:
                return self._send(400, {"error": str(exc)})
            except (KeyError, ValueError, TypeError, AttributeError, IndexError, RecursionError) as exc:
                return self._send(400, {"error": "请求不完整：%s" % exc})

    return H


def build_server(p: P, host: str, port: int) -> Tuple[ThreadingHTTPServer, App]:
    agent = running_under_agent()
    readonly = host not in LOOPBACK or agent
    app = App(p, readonly, "agent" if agent else ("host" if host not in LOOPBACK else ""))
    server = IPv6Server if ":" in host else Server
    httpd = server((host.strip("[]"), port), make_handler(app))
    return httpd, app


def serve(p: P, host: str = "127.0.0.1", port: int = 8765, open_browser: bool = False) -> None:
    try:
        httpd, app = build_server(p, host, port)
    except OSError as exc:
        raise LabError("端口 %d 用不了（%s）。换一个：lab dash --port 8766" % (port, exc))
    address = "[%s]" % host.strip("[]") if ":" in host else host
    url = "http://%s:%d/" % (address, httpd.server_address[1])
    if app.readonly:
        print("只读看板：%s" % url)
    else:
        url += "?t=" + app.token
        print("完整免输口令链接：%s" % url)
        print("口令：%s（如通过 IDE 端口转发打开了无口令链接，在看板顶部解锁栏粘贴此口令或完整链接即可操作）" % app.token)
    port = httpd.server_address[1]
    print("SSH 转发：ssh -L %d:%s:%d <服务器>。请勿分享链接或口令。Ctrl-C 退出。" % (port, address, port))
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n看板已关闭。", file=sys.stderr)
    finally:
        httpd.server_close()
