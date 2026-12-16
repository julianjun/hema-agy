"""Gemini import budget for a whole branch, counted by path before Git compression."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .util import RHError

MAX_FILES = 5_000
MAX_BYTES = 100_000_000


def _git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if proc.returncode:
        raise RHError("无法核对仓库容量 " + proc.stderr.decode(errors="replace")[:300])
    return proc.stdout


def _tree(root, ref):
    sizes = {}
    for row in _git(root, "ls-tree", "-rlz", ref).split(b"\0"):
        if row:
            meta, path = row.split(b"\t", 1)
            size = meta.split()[-1]
            sizes[os.fsdecode(path)] = 0 if size == b"-" else int(size)
    return sizes


def measure(sizes):
    count, total = len(sizes), sum(sizes.values())
    return {"files": count, "bytes": total, "remaining_files": MAX_FILES - count,
            "remaining_bytes": MAX_BYTES - total,
            "over": count > MAX_FILES or total > MAX_BYTES,
            "near": count >= MAX_FILES * 0.8 or total >= MAX_BYTES * 0.8,
            "largest": sorted(sizes.items(), key=lambda item: (-item[1], item[0]))[:5]}


def inspect(root, *, paths=None, staged=False):
    """Preview replacing only the hub's paths in HEAD, or check a checkout or staged tree."""
    root = Path(root)
    if staged:
        return measure(_tree(root, _git(root, "write-tree").strip().decode()))
    sizes = {}
    if (root / ".git").exists():
        if paths:
            sizes = {k: v for k, v in _tree(root, "HEAD").items()
                     if not any(k == p or k.startswith(p.rstrip("/") + "/") for p in paths)}
        names = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                     "--", *(paths or [])).split(b"\0")
        files = (root / os.fsdecode(n) for n in names if n)
    else:
        # The archive downloaded from github.com has no Git metadata.
        files = (p for p in root.rglob("*") if "__pycache__" not in p.parts)
    for path in files:
        if path.is_symlink() or path.is_file():
            sizes[path.relative_to(root).as_posix()] = path.lstat().st_size
    return measure(sizes)


def describe(stats):
    label = "超出导入上限" if stats["over"] else "容量预警" if stats["near"] else "仓库容量"
    return (f'{label}　{stats["files"]:,} / {MAX_FILES:,} 个文件，'
            f'{stats["bytes"] / 1_000_000:.2f} / {MAX_BYTES / 1_000_000:g} MB'
            f'（{stats["bytes"]:,} 字节）')


def history_hint(root):
    """An advisory only. Git object storage varies with packing and clone depth."""
    if not (Path(root) / ".git").exists():
        return ""
    try:
        if _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
            return ""
        size = int(_git(root, "rev-list", "--objects", "--disk-usage", "HEAD"))
    except (RHError, ValueError):
        return ""
    hint = f"本地分支含历史的 Git 对象约 {size / 1_000_000:.2f} MB，独立于当前文件统计。"
    if size >= MAX_BYTES * 0.8:
        hint += "请复用已有大文件，避免反复提交二进制副本。"
    return hint


def require_fit(stats):
    if stats["over"]:
        largest = "\n".join(f"  {n:,} 字节  {p}" for p, n in stats["largest"])
        raise RHError(describe(stats) + "。请先合并重复附件、清理生成副本，保留开发所需证据。最大的文件为\n" + largest)
    return stats
