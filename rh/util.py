"""Shared helpers: paths, atomic writes, frontmatter, IDs, locks, time."""
from __future__ import annotations

import contextlib
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from . import yamlish

RH_HOME = Path(__file__).resolve().parent.parent  # repository root of the harness


class RHError(Exception):
    """User-facing error; the CLI prints the message and exits 2."""


# ─── time / text ───────────────────────────────────────────────────────────

def now_iso() -> str:
    return _dt.datetime.now().astimezone().replace(microsecond=0).isoformat()


def today() -> str:
    return _dt.date.today().isoformat()


def parse_iso(s: Optional[str]) -> Optional[_dt.datetime]:
    if not s:
        return None
    try:
        d = _dt.datetime.fromisoformat(str(s))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.astimezone()
    return d


def slugify(text: str, maxlen: int = 40) -> str:
    """ASCII words and CJK characters survive (readable Chinese filenames); the rest become '-'."""
    t = unicodedata.normalize("NFKC", str(text))
    t = re.sub(r"[^A-Za-z0-9\u4e00-\u9fff]+", "-", t).strip("-").lower()
    if re.search(r"[\u4e00-\u9fff]", t):
        maxlen = min(maxlen, 24)
    if not t:
        t = "item-" + hashlib.sha1(str(text).encode("utf-8")).hexdigest()[:6]
    return t[:maxlen].rstrip("-")


def sha256_file(path: Path, limit: int = 64 * 1024 * 1024) -> Optional[str]:
    try:
        if path.stat().st_size > limit:
            return None
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


# ─── atomic IO ─────────────────────────────────────────────────────────────

def atomic_write(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def write_json(path: Path, data: Any) -> None:
    atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


@contextlib.contextmanager
def file_lock(path: Path) -> Iterator[None]:
    """Advisory inter-process lock (fcntl on POSIX, best effort elsewhere)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "a+")
    try:
        try:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        except ImportError:  # pragma: no cover - non-POSIX
            pass
        yield
    finally:
        try:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        except ImportError:  # pragma: no cover
            pass
        fh.close()


# ─── frontmatter ───────────────────────────────────────────────────────────

_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n?", re.S)


def split_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    m = _FM.match(text)
    if not m:
        return {}, text
    data = yamlish.load(m.group(1)) or {}
    if not isinstance(data, dict):
        raise RHError("frontmatter must be a mapping")
    return data, text[m.end():]


def join_frontmatter(meta: Dict[str, Any], body: str) -> str:
    return "---\n" + yamlish.dump(meta) + "---\n" + (body if body.startswith("\n") else "\n" + body)


def read_doc(path: Path) -> Tuple[Dict[str, Any], str]:
    return split_frontmatter(Path(path).read_text(encoding="utf-8"))


def write_doc(path: Path, meta: Dict[str, Any], body: str) -> None:
    atomic_write(path, join_frontmatter(meta, body))


# ─── project discovery ─────────────────────────────────────────────────────

def find_project(start: Optional[Path] = None, required: bool = True) -> Optional[Path]:
    env = os.environ.get("RH_PROJECT")
    if env:
        return Path(env).expanduser().resolve()
    cur = Path(start or os.getcwd()).resolve()
    for p in [cur] + list(cur.parents):
        if (p / ".research").is_dir() or (p / "research" / "project.md").is_file():
            return p
    if required:
        raise RHError("not inside a research project (run `rh init` first, or set RH_PROJECT)")
    return None


def linked_source(root: Path, target: Path) -> bool:
    """Recognize only an installed pack's exact code root, never nested symlinks."""
    try:
        parts = target.relative_to(root.resolve()).parts
        if (not parts or parts[0] not in ("configs", "scripts", "src", "misc")
                or any(p.startswith(".") for p in parts)):
            return False
        link = root / parts[0]
        if not link.is_symlink():
            return False
        applied = read_json(root / ".research/packs.json", {}) or {}
        for name in applied:
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
                continue
            base = RH_HOME / "packs" / name / "project" / parts[0]
            if base == link.resolve() and base.joinpath(*parts[1:]) == target.resolve():
                return True
    except (ValueError, OSError, RuntimeError):
        pass
    return False


def rel(path: Path, root: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        if linked_source(Path(root), Path(path)):
            return str(Path(path).relative_to(Path(root).resolve()))
        return str(path)


# ─── IDs ───────────────────────────────────────────────────────────────────

def next_id(directory: Path, prefix: str, width: int = 3, sep: str = "") -> str:
    """Allocate the next ID like H004 / EXP-012 by scanning existing entries."""
    pat = re.compile(r"^" + re.escape(prefix + sep) + r"(\d+)")
    best = 0
    if directory.is_dir():
        for p in directory.iterdir():
            m = pat.match(p.name)
            if m:
                best = max(best, int(m.group(1)))
    return "%s%s%0*d" % (prefix, sep, width, best + 1)


def eprint(*a: Any) -> None:
    print(*a, file=sys.stderr)


def as_list(v: Any) -> List[Any]:
    if v is None or v == "":
        return []
    if isinstance(v, list):
        return v
    if isinstance(v, str) and "," in v:
        return [x.strip() for x in v.split(",") if x.strip()]
    return [v]


def parse_kv(items: Optional[List[str]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for it in items or []:
        if "=" not in it:
            raise RHError("expected key=value, got %r" % it)
        k, v = it.split("=", 1)
        out[k.strip()] = yamlish._scalar(v)
    return out
