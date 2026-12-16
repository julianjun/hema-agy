"""Tiny HTTP layer for literature APIs (stdlib only, injectable for tests).

Status conventions (shared with verification, after ARIS verify_papers):
  -1                  network error / timeout
  401, 403            refusal (proxy, policy, missing key)       → never "unverified"
  406, 408, 429, 5xx  transient (arXiv answers 406 intermittently)
Bodies that are HTML challenges (e.g. DBLP's anti-bot page) are reported as status 403.
"""
from __future__ import annotations

import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Dict, Optional, Tuple

from .. import __version__

Fetcher = Callable[[str, Dict[str, str], float], Tuple[int, Optional[str]]]

_last_call: Dict[str, float] = {}
MIN_INTERVAL = {"export.arxiv.org": 3.0, "api.semanticscholar.org": 1.1, "dblp.org": 1.0}


def user_agent() -> str:
    contact = os.environ.get("RH_CONTACT_EMAIL")  # only sent when the user opts in
    return "research-harness/%s%s" % (__version__, (" (mailto:%s)" % contact) if contact else "")


def _urllib_get(url: str, headers: Dict[str, str], timeout: float) -> Tuple[int, Optional[str]]:
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", errors="replace")
        except Exception:
            body = None
        return e.code, body
    except Exception:
        return -1, None


FETCH: Fetcher = _urllib_get


def is_transient(status: int) -> bool:
    return status == -1 or status in (406, 408, 429) or 500 <= status < 600


def is_refusal(status: int) -> bool:
    return status in (401, 403, 407)


def looks_like_challenge(body: Optional[str]) -> bool:
    if not body:
        return False
    head = body.lstrip()[:600].lower()
    return head.startswith("<!doctype html") or head.startswith("<html") or "anubis" in head


def get(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 30, retries: int = 1,
        expect: str = "json") -> Tuple[int, Optional[str]]:
    host = urllib.parse.urlparse(url).netloc
    h = {"User-Agent": user_agent(), "Accept": "application/json" if expect == "json" else "*/*"}
    h.update(headers or {})
    status, body = -1, None
    for attempt in range(retries + 1):
        gap = MIN_INTERVAL.get(host, 0.0)
        wait = _last_call.get(host, 0.0) + gap - time.monotonic()
        if wait > 0 and FETCH is _urllib_get:
            time.sleep(wait)
        status, body = FETCH(url, h, timeout)
        _last_call[host] = time.monotonic()
        if status == 200 and expect == "json" and looks_like_challenge(body):
            return 403, body
        if not is_transient(status) or attempt == retries:
            break
        if FETCH is _urllib_get:
            time.sleep(min(8.0, 1.5 * (2 ** attempt)))
    return status, body


def qs(params: Dict[str, object]) -> str:
    return urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
