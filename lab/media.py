"""Local dashboard media. Only regular files in the allowed trees may be served."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Optional

from .core import P, read_json

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".pdf"}
IMAGE_SUFFIXES = tuple(EXTENSIONS)
DIAGNOSTIC = re.compile(r"worst|best|samples?|near|pairs?|diagnostic|calibration|confusion", re.I)
_pdf_lock = threading.Lock()  # PyMuPDF must not be used concurrently between threads.


def checked(p: P, path: Path) -> Path:
    # Reject redirects even to a different experiment within runs/.
    if path.resolve() != p.root.resolve() / path.relative_to(p.root) or not path.is_file():
        raise FileNotFoundError
    return path


def artifact(p: P, parts: list) -> Path:
    if not parts or any(s in ("", ".", "..") or "/" in s or "\\" in s or "\0" in s for s in parts):
        raise FileNotFoundError
    if parts[0] != "runs" and not (len(parts) >= 5 and parts[0] == "research"
                                  and parts[1] in ("rounds", "trash") and parts[3] == "charts"
                                  and re.fullmatch(r"R[0-9]+", parts[2])):
        raise FileNotFoundError
    path = p.root.joinpath(*parts)
    if path.suffix.lower() not in EXTENSIONS:
        raise FileNotFoundError
    return checked(p, path)


@lru_cache(maxsize=1)
def _fitz():
    try:
        import fitz
        return fitz if hasattr(fitz, "open") else None
    except (ImportError, OSError, RuntimeError):
        return None


@lru_cache(maxsize=256)
def _count(path: Path, mtime: int, size: int, fallback: bool) -> Optional[int]:
    if _fitz():
        try:
            with _pdf_lock, _fitz().open(str(path)) as doc:
                return len(doc)
        except Exception:  # Optional backend, including corrupt/encrypted PDFs.
            pass
    if fallback:
        try:
            info = subprocess.run(["pdfinfo", str(path)], env=dict(os.environ, LC_ALL="C"),
                                  capture_output=True, timeout=3, check=True)
            match = re.search(rb"^Pages:\s+(\d+)", info.stdout, re.M)
            if match:
                return int(match[1])
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def charts(p: P, directory: Path) -> list:
    files = []
    for path in sorted((directory / "charts").glob("*")):
        if path.suffix.lower() not in EXTENSIONS:
            continue
        try:
            st = checked(p, path).stat()
        except (OSError, RuntimeError):
            continue
        ext = path.suffix.lower()
        pages = _count(path, st.st_mtime_ns, st.st_size, False) if ext == ".pdf" else None
        files.append(dict(name=path.name, ext=ext, size=st.st_size, pages=pages))
    return files


def _run_images(run: Path) -> list:
    # On NFS even DirEntry.is_file() can cost a round trip. Rank by name before stat.
    images = []
    pending = [run]
    ignore = (".bmp", ".tif", ".tiff", ".gz", ".zip", ".csv", ".json", ".tsv", ".txt",
              ".npy", ".npz", ".pt", ".pth", ".pkl", ".h5", ".parquet", ".safetensors")
    while pending:
        directory = pending.pop()
        try:
            names = sorted(os.listdir(directory))
        except OSError:
            continue
        for name in names:
            if name.startswith(".") or name == "cache" or name.lower().endswith(ignore):
                continue
            if name.lower().endswith(IMAGE_SUFFIXES):
                priority = 0 if DIAGNOSTIC.search(name) else 1 if DIAGNOSTIC.search(str(directory)) else 2
                if priority < 2 or len(images) < 48:
                    images.append((priority, directory / name))
            else:
                child = directory / name
                if not child.is_symlink() and child.is_dir():
                    pending.append(child)
    selected = []
    for priority, file in sorted(images):
        if not file.is_symlink() and file.is_file():
            selected.append((priority, file))
            if len(selected) == 48:
                break
    return selected


def diagnostics(p: P, rid: str) -> dict:
    groups = {}
    base = p.runs / rid
    if base.resolve() != p.root.resolve() / "runs" / rid:
        return groups
    for exp in sorted(base.glob("E*")):
        if not re.fullmatch(r"E[0-9]+", exp.name) or exp.is_symlink() or not exp.is_dir():
            continue
        candidates = []
        runs = [r for r in sorted(exp.iterdir(), reverse=True) if not r.is_symlink() and r.is_dir()]
        with ThreadPoolExecutor(max_workers=6) as pool:
            for images in pool.map(_run_images, runs):
                # Interleave runs so a single run cannot hide all others.
                candidates.extend((priority, i, file) for i, (priority, file) in enumerate(images))
        groups[exp.name] = [dict(exp=exp.name, run=file.relative_to(exp).parts[0], name=file.name,
                                 rel=file.relative_to(p.root).as_posix(), ext=file.suffix.lower())
                            for _, _, file in sorted(candidates, key=lambda row: row[:2])[:48]]
    return groups


def _render(path: Path, page: int) -> bytes:
    if _fitz():
        try:
            with _pdf_lock, _fitz().open(str(path)) as doc:
                return doc[page].get_pixmap(dpi=150).tobytes("png")
        except Exception:
            pass
    try:
        number = str(page + 1)
        result = subprocess.run(["pdftoppm", "-f", number, "-l", number, "-singlefile", "-r", "150",
                                 "-png", str(path)], capture_output=True, timeout=15, check=True)
        if result.stdout.startswith(b"\x89PNG"):
            return result.stdout
    except (OSError, subprocess.SubprocessError):
        pass
    raise FileNotFoundError


def preview(p: P, path: Path, page: int):
    st = path.stat()
    count = _count(path, st.st_mtime_ns, st.st_size, True)
    if page < 0 or (count is not None and page >= count):
        raise FileNotFoundError
    key = repr((str(path.resolve()), st.st_mtime_ns, st.st_size, page))
    directory = p.local / "cache" / "previews"
    if directory.resolve() != p.root.resolve() / ".lab/cache/previews":
        raise FileNotFoundError
    cached = directory / (hashlib.sha1(key.encode()).hexdigest() + ".png")
    if cached.is_file():
        return checked(p, cached).read_bytes(), count
    png = _render(path, page)
    directory.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(dir=directory, delete=False)
    try:
        with tmp:
            tmp.write(png)
        os.replace(tmp.name, cached)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return png, count


def run_log(p: P, rid: str, eid: str, run: str, tail: int) -> dict:
    if not (re.fullmatch(r"R[0-9]+", rid) and re.fullmatch(r"E[0-9]+", eid)
            and re.fullmatch(r"[\w-]{1,128}", run)):
        raise FileNotFoundError
    root = p.runs / rid / eid / run
    meta_path = root / "meta.json"
    meta = read_json(checked(p, meta_path), {}) if meta_path.exists() else {}
    # Seek backwards so a short tail does not read an entire training log.
    tail = max(1, min(tail, 1000))
    with checked(p, root / "log.txt").open("rb") as f:
        size = pos = f.seek(0, os.SEEK_END)
        chunks, breaks = [], 0
        while pos and breaks <= tail and size - pos < 4 * 1024**2:
            length = min(pos, 65536)
            pos -= length
            f.seek(pos)
            chunk = f.read(length)
            chunks.append(chunk)
            breaks += chunk.count(b"\n")
    lines = b"".join(reversed(chunks)).splitlines(keepends=True)
    return dict(lines=b"".join(lines[-tail:]).decode("utf-8", "replace"), size_bytes=size,
                truncated=bool(pos or len(lines) > tail), status=meta.get("status", "unknown"), meta=meta)


def evidence_errors(p: P, rid: str) -> list:
    """Check references against the same allowlist and PDF page counts as the dashboard."""
    from .core import read_text
    from .rounds import parse_results, parse_reply

    d = p.round_dir(rid)
    results = parse_results(read_text(d / "results.md"))
    reply = parse_reply(read_text(d / "reply.md"))
    tables = set()
    problems = []
    for eid, item in results.items():
        if not item["state"].startswith(("完成", "部分完成")):
            continue
        body = item["core_md"]
        if not body:
            problems.append(eid + " 缺「核心结果」，请整理关键数字和对比表。")
        heads = re.findall(r"^\*\*表\s*(\d+-\d+)\s+.+?\*\*\s*$", body, re.M)
        if re.search(r"^\|[ :|-]+\|", body, re.M) and not heads:
            problems.append(eid + " 请给核心表格加编号标题，例如 **表 1-1　跨库对比**。")
        for tid in heads:
            if tid in tables:
                problems.append(eid + " 表号重复 " + tid)
            tables.add(tid)
        if not item["figures"] and "无对应图" not in item["text"]:
            problems.append(eid + " 缺精选图表与实拍样例，确实无对应图请说明原因。")
    for key, item in [*results.items(), *reply["items"].items()]:
        if "回收站" in item["title"]:
            continue
        body = item.get("final_md", item.get("core_md", ""))
        for ref in re.findall(r"\]\(results\.md#table-([^)]+)\)", body):
            if ref not in tables:
                problems.append("%s 引用了不存在的表 %s" % (key, ref))
        links = {(f["path"], f["page"]) for f in item["figures"]}
        for name, page in re.findall(r"\]\(((?:charts|runs)/[^)#]+)(?:#page=(\d+))?\)", body):
            links.add((name, int(page) if page else None))
        for name, page in links:
            parts = name.split("/")
            if parts[0] == "charts":
                parts = ["research", "rounds", rid, *parts]
            try:
                path = artifact(p, parts)
                if page is not None:
                    st = path.stat()
                    if path.suffix.lower() != ".pdf" or page < 1:
                        raise ValueError
                    count = _count(path, st.st_mtime_ns, st.st_size, True)
                    if count is not None and page > count:
                        raise ValueError
            except (OSError, RuntimeError, ValueError):
                problems.append("%s 证据文件或页码无效 %s%s" % (key, name, "" if page is None else "#page=%d" % page))
    return problems
