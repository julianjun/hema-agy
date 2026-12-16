"""Push the readable record to GitHub so Gemini web (and you) can read it, within its import limits.

Gemini web imports a repository only if it has ≤ 5,000 files and ≤ 100 MB (counted over the
files of the branch).  Before committing we count, warn at 80 %, and refuse to stage:
  * raw data, medical images, weights, archives, anything over the per-file limit;
  * images outside research/**/charts/ (charts are plots, never patient images);
  * files that look like they contain keys or tokens.
Nothing is force-pushed and history is never rewritten.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .core import P, LabError, load_config

BLOCK_EXT = {".pt", ".pth", ".ckpt", ".safetensors", ".onnx", ".bin", ".h5", ".hdf5", ".npy", ".npz", ".pkl",
             ".pickle", ".parquet", ".feather", ".arrow", ".lmdb", ".mdb", ".db", ".sqlite", ".zip", ".tar", ".gz",
             ".tgz", ".7z", ".rar", ".nii", ".mha", ".mhd", ".nrrd", ".dcm", ".svs", ".ndpi", ".mrxs", ".tif",
             ".tiff", ".bmp", ".raw", ".mat", ".joblib"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
ALLOWED_GZ = re.compile(r"^papers/top-venues-\d+\.jsonl\.gz$")
ALLOWED_IMAGES = re.compile(r"^(research/(.+/)?charts/[^/]+|guides/img/[^/]+)$")
SECRET_RE = re.compile(r"(sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|"
                       r"-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abp]-[A-Za-z0-9-]{20,})")
TEXT_EXT = {".md", ".py", ".json", ".jsonl", ".txt", ".yaml", ".yml", ".toml", ".cfg", ".ini", ".sh", ".csv", ".tsv"}


def _git(root: Path, *args: str, check: bool = False) -> Tuple[int, str]:
    try:
        r = subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as exc:
        if check:
            raise LabError("git 没能运行：%s" % exc)
        return 1, str(exc)
    if check and r.returncode != 0:
        raise LabError("git %s 失败：%s" % (" ".join(args), r.stdout.strip()[-500:]))
    return r.returncode, r.stdout


def candidate_files(root: Path) -> List[str]:
    """Files that would be on the branch after `git add -A`: tracked (still present) + untracked not ignored."""
    code, out = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if code != 0:
        raise LabError("这里不是 git 仓库，或 git 不可用。")
    return sorted({f for f in out.split("\0") if f and (root / f).is_file()})


def why_blocked(root: Path, rel: str, max_file: int) -> str:
    path = root / rel
    ext = path.suffix.lower()
    name = path.name.lower()
    if name in (".env",) or name.startswith(".env."):
        return "环境变量文件可能有密钥"
    if ext == ".gz" and ALLOWED_GZ.match(rel):
        return ""
    if name.endswith(".nii.gz") or ext in BLOCK_EXT:
        return "数据、权重或压缩包（%s）" % ext
    if ext in IMAGE_EXT and not ALLOWED_IMAGES.match(rel):
        return "图像只允许放在 research/**/charts/（只放统计图表，不放样本/病例图像）"
    try:
        size = path.stat().st_size
    except OSError:
        return ""
    if size > max_file and not ALLOWED_GZ.match(rel):
        return "单个文件 %.1f MB，超过 %.1f MB" % (size / 1e6, max_file / 1e6)
    if ext in TEXT_EXT and size < 2_000_000:
        try:
            if SECRET_RE.search(path.read_text(encoding="utf-8", errors="ignore")):
                return "看起来含有密钥或令牌"
        except OSError:
            pass
    return ""


def capacity(p: P) -> Dict[str, Any]:
    cfg = load_config(p)["sync"]
    files = candidate_files(p.root)
    blocked = []
    ok = []
    for f in files:
        reason = why_blocked(p.root, f, int(cfg["max_file_bytes"]))
        (blocked if reason else ok).append((f, reason))
    total = sum((p.root / f).stat().st_size for f, _ in ok)
    biggest = sorted(((p.root / f).stat().st_size, f) for f, _ in ok)[-5:][::-1]
    return {"files": len(ok), "bytes": total, "max_files": int(cfg["max_files"]), "max_bytes": int(cfg["max_bytes"]),
            "warn_ratio": float(cfg["warn_ratio"]), "blocked": blocked, "biggest": biggest}


def describe_capacity(c: Dict[str, Any]) -> str:
    lines = ["仓库容量：%d / %d 个文件，%.2f / %.0f MB（Gemini 网页版导入上限）"
             % (c["files"], c["max_files"], c["bytes"] / 1e6, c["max_bytes"] / 1e6)]
    if c["files"] >= c["warn_ratio"] * c["max_files"] or c["bytes"] >= c["warn_ratio"] * c["max_bytes"]:
        lines.append("⚠️ 已超过 %d%%：先看下面最大的文件，去掉重复生成物。" % int(c["warn_ratio"] * 100))
        lines += ["   %8.2f MB  %s" % (s / 1e6, f) for s, f in c["biggest"]]
    if c["blocked"]:
        lines.append("这些文件不会上传（%d 个）：" % len(c["blocked"]))
        lines += ["   · %s —— %s" % (f, r) for f, r in c["blocked"][:15]]
        if len(c["blocked"]) > 15:
            lines.append("   · ……共 %d 个" % len(c["blocked"]))
    return "\n".join(lines)


def sync(p: P, message: str, dry_run: bool = False, push: bool = True) -> Dict[str, Any]:
    from . import board
    board.write_index(p)
    c = capacity(p)
    over = c["files"] > c["max_files"] or c["bytes"] > c["max_bytes"]
    result: Dict[str, Any] = {"capacity": c, "committed": False, "pushed": False, "message": ""}
    if over:
        result["message"] = "超过 Gemini 导入上限，这次不提交。先清理再试。"
        return result
    if dry_run:
        result["message"] = "只检查，没有提交。"
        return result
    ok_files = [f for f in candidate_files(p.root) if not why_blocked(p.root, f, int(load_config(p)["sync"]["max_file_bytes"]))]
    for i in range(0, len(ok_files), 200):
        _git(p.root, "add", "--", *ok_files[i:i + 200], check=True)
    _git(p.root, "add", "-u", check=True)  # deletions and edits of tracked files
    for f, _ in c["blocked"]:
        _git(p.root, "reset", "-q", "--", f)
    code, out = _git(p.root, "diff", "--cached", "--quiet")
    if code == 0:
        result["message"] = "没有新的改动。"
    else:
        _git(p.root, "commit", "-q", "-m", message or "lab: 更新研究记录", check=True)
        result["committed"] = True
    if push:
        remote = load_config(p)["sync"].get("remote", "origin")
        code, branch = _git(p.root, "rev-parse", "--abbrev-ref", "HEAD")
        code_r, _ = _git(p.root, "remote", "get-url", remote)
        if code_r != 0:
            result["message"] += " 没有配置远程仓库 %s，只在本地提交。" % remote
            return result
        code, out = _git(p.root, "push", remote, branch.strip())
        result["pushed"] = code == 0
        if code != 0:
            result["message"] += " 推送失败（没有强推）：%s" % out.strip()[-300:]
    return result
