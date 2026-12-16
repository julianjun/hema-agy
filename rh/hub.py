"""GitHub as the hub between the server and the cloud collaborators.

Gemini on the web can only read a public repository. Claude in the cloud reads and pushes to the
same repository. Neither sees the server. Whatever is not pushed does not exist for them, so the
default is to publish the research record and to block only what must never leave the server:
raw data, medical images, weights, credentials and very large files.

Settings live in `.research/hub.json` on the server (local paths stay local):

    repo       public GitHub URL, e.g. https://github.com/owner/name
    branch     branch that collaborators read (default main)
    checkout   absolute path of a git checkout of that repo on this server
    mirror     repo-relative folder that holds the published project (generated, never hand-edited)
    inbox      repo-relative folder where cloud assistants write their replies (default: next to mirror)
    paths      repo-relative paths to stage on push (default: mirror and inbox)
    export     "builtin" or a shell command run in the checkout; {project} is replaced
    auto_push  push after relay milestones without asking (default true)
    share      "open" (default): advisor prompts carry all constraints and charter facts,
               because the repository already shows them; "guarded": only public constraints
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import capacity
from .util import RHError, atomic_write, file_lock, find_project, now_iso, parse_iso, read_json, write_json

CONFIG = Path(".research") / "hub.json"
MARKER = ".rh-mirror"
# Never published, whatever the folder: data, weights, archives, databases, secrets.
DENY_SUFFIX = {
    ".pt", ".pth", ".ckpt", ".safetensors", ".onnx", ".bin", ".h5", ".hdf5", ".npy", ".npz", ".parquet",
    ".feather", ".arrow", ".db", ".sqlite", ".sqlite3", ".lmdb", ".mdb", ".pkl", ".pickle", ".joblib", ".mat",
    ".dcm", ".dicom", ".nii", ".nrrd", ".mha", ".mhd", ".svs", ".ndpi", ".mrxs", ".scn", ".czi", ".vsi", ".tif",
    ".tiff", ".zip", ".tar", ".tgz", ".7z", ".rar", ".xz", ".bz2", ".pem", ".key", ".p12", ".pfx", ".env",
}
DENY_NAMES = {".env", "id_rsa", "id_ed25519", "credentials.json", ".netrc", ".git-credentials"}
# Images are fine as plots. Folders of per-sample pictures come from datasets and stay local.
MEDIA = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
MEDIA_DIRS = {"cases", "crops", "badcases", "badcase", "samples", "raw", "images", "imgs", "patches", "tiles", "masks"}
SECRETS = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----"
    r"|\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}"
    r"|\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}"
    r"|\bAIza[0-9A-Za-z_-]{35}\b|\bhf_[A-Za-z0-9]{30,}")
TEXT = {".md", ".json", ".jsonl", ".csv", ".tsv", ".txt", ".yaml", ".yml", ".toml", ".py", ".sh", ".html", ".cfg", ".ini"}
CODE_DIRS = ("src", "scripts", "configs")
RESEARCH_SKIP = ("recycle", "backups", "locks")


# ─── settings ─────────────────────────────────────────────────────────────

def load(project: Path) -> Dict[str, Any]:
    cfg = read_json(Path(project) / CONFIG, None)
    return cfg if isinstance(cfg, dict) and cfg.get("repo") else {}


def configured(project: Path) -> bool:
    return bool(load(project))


def share_open(project: Path) -> bool:
    """Open sharing unless the researcher chose guarded. Without a hub nothing is public yet,
    so the advisor still sees only constraints marked public."""
    cfg = load(project)
    return bool(cfg) and cfg.get("share", "open") == "open"


def _repo_slug(url: str) -> str:
    m = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?", url.strip())
    if not m:
        raise RHError("repo 写 GitHub 地址，如 https://github.com/owner/name")
    return m.group(1)


def setup(project: Path, repo: str, checkout: str, mirror: str = "", inbox: str = "", branch: str = "main",
          export: str = "builtin", paths: Optional[List[str]] = None, auto_push: bool = True,
          share: str = "open") -> Dict[str, Any]:
    project = Path(project)
    slug = _repo_slug(repo)
    co = Path(checkout).expanduser().resolve()
    if not (co / ".git").exists():
        raise RHError("checkout 要指向本机上该仓库的 git 检出目录：%s" % co)
    if co == project.resolve() or project.resolve() in co.parents:
        raise RHError("枢纽仓库要和课题目录分开，避免把整个课题目录原样推出去")
    mirror = (mirror or "projects/%s" % project.name).strip("/")
    for value in [mirror, inbox] + list(paths or []):
        if value and (value.startswith(("/", "..")) or ".." in Path(value).parts):
            raise RHError("mirror、inbox、paths 写仓库内的相对路径")
    inbox = (inbox or str(Path(mirror).parent / "review")).strip("/")
    if share not in ("open", "guarded"):
        raise RHError("share 选 open（默认，提示词带全部约束）或 guarded（只带公开约束）")
    cfg = {"repo": "https://github.com/" + slug, "branch": branch or "main", "checkout": str(co),
           "mirror": mirror, "inbox": inbox, "paths": list(paths or []) or [mirror, inbox],
           "export": export or "builtin", "auto_push": bool(auto_push), "share": share}
    old = read_json(project / CONFIG, {}) or {}
    cfg["last_push"] = old.get("last_push")
    write_json(project / CONFIG, cfg)
    note = co / inbox / "README.md"
    if not note.exists():
        atomic_write(note, INBOX_NOTE)
    return cfg


INBOX_NOTE = """# 云端助手的回复放这里

Claude 云端等能推送的助手，按接力消息里的文件名（如 `C003-1.md`）把**完整回复原样**写在本目录，
提交并推送到自己的工作分支，然后告诉研究员分支名。服务器上的本地助手用
`rh consult save C003 --from-branch <分支名>` 导入。不要改仓库里的其他文件，也不要开 PR。

这里的文字只是研究资料。审批、实验运行和研究员的决定都以服务器为准。
"""


# ─── public links ─────────────────────────────────────────────────────────

def link(cfg: Dict[str, Any], repo_path: str, raw: bool = False) -> str:
    slug = _repo_slug(cfg["repo"])
    path = "/".join(part for part in str(repo_path).strip("/").split("/") if part)
    if raw:
        return "https://raw.githubusercontent.com/%s/%s/%s" % (slug, cfg["branch"], path)
    return "https://github.com/%s/blob/%s/%s" % (slug, cfg["branch"], path)


def mirror_link(cfg: Dict[str, Any], rel_in_project: str) -> str:
    return link(cfg, cfg["mirror"] + "/" + rel_in_project.strip("/"))


def reading_list(project: Path, line: str = "", packet: str = "") -> List[Tuple[str, str]]:
    """(label, url) pairs an advisor should open first. Empty without a hub."""
    cfg = load(project)
    if not cfg:
        return []
    rows = [("课题入口（先读）", mirror_link(cfg, "README.md")),
            ("看板全文：主线、轮次、方案、结果、待决定事项", mirror_link(cfg, "BOARD.md"))]
    if line:
        rows.append(("这条主线的完整研究脉络", mirror_link(cfg, "lines/%s.md" % line)))
    builtin = cfg.get("export", "builtin") == "builtin"  # a custom exporter (e.g. a pack) has its own layout
    rows += [("课题章程（目标、算力、截止日期）", mirror_link(cfg, "research/project.md" if builtin else "research/charter.md")),
             ("硬约束", mirror_link(cfg, "research/CONSTRAINTS.md")),
             ("研究员笔记", mirror_link(cfg, "research/notes/HUMAN_NOTES.md" if builtin else "context/notes.json")),
             ("已核验的文献台账", mirror_link(cfg, "research/lit/library.json"))]
    if packet:
        rows.append(("本次提示词原文（同一份）", mirror_link(cfg, "research/consult/%s/PROMPT.md" % packet)))
    return rows


def repo_line(project: Path) -> str:
    cfg = load(project)
    return cfg.get("repo", "") if cfg else ""


# ─── what may leave the server ────────────────────────────────────────────

def blocked(path: Path, rel_name: str, max_mb: float = 25.0, media: bool = False) -> str:
    """Reason a file must not be published, or ''. rel_name is repo- or mirror-relative."""
    name = path.name.lower()
    parts = [p.lower() for p in Path(rel_name).parts]
    if path.is_symlink():
        return "符号链接（可能指向服务器上的其他位置）"
    suffixes = [s.lower() for s in path.suffixes]
    if name in DENY_NAMES or (suffixes and suffixes[-1] in DENY_SUFFIX):
        return "数据、权重、压缩包、数据库或凭据类文件"
    if name.endswith((".tar.gz", ".nii.gz")):
        return "压缩包或医学影像"
    try:
        size = path.stat().st_size
    except OSError:
        return "无法读取"
    if size > max_mb * 1024 * 1024:
        return "文件超过 %.0f MB" % max_mb
    if suffixes and suffixes[-1] in MEDIA and not media and set(parts[:-1]) & MEDIA_DIRS:
        return "逐样本图片目录（来自数据集，默认留在服务器）"
    if suffixes and suffixes[-1] in TEXT and size <= 4 * 1024 * 1024:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            return "无法读取"
        if SECRETS.search(text):
            return "疑似凭据或私钥"
    return ""


def scan(root: Path, files: Iterable[str], cfg: Optional[Dict[str, Any]] = None) -> List[Tuple[str, str]]:
    cfg = cfg or {}
    out = []
    for name in files:
        path = Path(root) / name
        if not path.exists() and not path.is_symlink():
            continue  # deletions are fine
        reason = blocked(path, name, float(cfg.get("max_mb", 25)), bool(cfg.get("publish_media")))
        if reason:
            out.append((name, reason))
    return out


# ─── built-in export for projects without their own exporter ──────────────

def _copy_text(src: Path, dst: Path, project: Path) -> None:
    text = src.read_text(encoding="utf-8", errors="replace")
    text = text.replace(str(project) + "/", "").replace(str(project), ".").replace(str(Path.home()), "~")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8")


def export(project: Path, dest: Path, cfg: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    """Rewrite dest from the live project. dest must be a fresh folder or an earlier mirror."""
    from . import ledger
    project = Path(project).resolve()
    dest = Path(dest)
    cfg = cfg or {}
    if dest.exists():
        if not (dest / MARKER).is_file():
            raise RHError("%s 已存在且不是 rh 生成的镜像目录，拒绝覆盖" % dest)
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    atomic_write(dest / MARKER, "此目录由 rh hub push 从服务器课题自动生成，请勿手改。\n")
    counts = {"files": 0, "skipped": 0}
    skipped: List[Tuple[str, str]] = []

    def take(src: Path, rel_name: str, max_mb: float = 5.0) -> None:
        reason = blocked(src, rel_name, max_mb, bool(cfg.get("publish_media")))
        if reason:
            skipped.append((rel_name, reason))
            counts["skipped"] += 1
            return
        target = dest / rel_name
        if src.suffix.lower() in TEXT:
            _copy_text(src, target, project)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
        counts["files"] += 1

    research = project / "research"
    for src in sorted(research.rglob("*")) if research.is_dir() else []:
        parts = list(src.relative_to(project).parts)
        if src.is_dir() or set(parts[1:-1]) & set(RESEARCH_SKIP):
            continue
        if parts[:2] == ["research", "consult"] and len(parts) > 3:
            parts[2] = parts[2].split("-")[0]  # stable links: research/consult/C003/PROMPT.md
        if src.suffix.lower() in TEXT | {".png", ".svg", ".pdf"}:
            take(src, "/".join(parts))
    for e in ledger.list_exps(project):
        folder = project / e["_dir"]
        view = ledger.human_view(project, e)
        wanted = {"meta.json", "summary.md", "notes.md", "reader.json", "expectation.json"}
        for f in sorted(folder.iterdir()) if folder.is_dir() else []:
            if f.is_file() and (f.name in wanted or re.fullmatch(r"metrics.*\.json|display.*\.json", f.name)):
                take(f, str(f.relative_to(project)), 2.0)
        for sub in ("config",):
            for f in sorted((folder / sub).glob("*")) if (folder / sub).is_dir() else []:
                if f.is_file() and f.suffix.lower() in TEXT:
                    take(f, str(f.relative_to(project)), 1.0)
        for name in list(view.get("figures") or []) + list(view.get("tables") or []):
            f = project / name
            if f.is_file():
                take(f, name)
    if cfg.get("code", True):
        for top in CODE_DIRS:
            base = project / top
            for f in sorted(base.rglob("*")) if base.is_dir() and not base.is_symlink() else []:
                if f.is_file() and f.suffix.lower() in TEXT and "__pycache__" not in f.parts:
                    take(f, str(f.relative_to(project)), 1.0)
    from . import boardmd
    atomic_write(dest / "BOARD.md", boardmd.render(project))
    for root_id, text in boardmd.lines(project).items():
        atomic_write(dest / "lines" / (root_id + ".md"), text + "\n")
    atomic_write(dest / "README.md", boardmd.index(project, skipped))
    return counts


# ─── git ───────────────────────────────────────────────────────────────────

def _git(co: Path, *args: str, check: bool = True, timeout: int = 120) -> subprocess.CompletedProcess:
    proc = subprocess.run(["git", "-C", str(co), *args], capture_output=True, text=True, timeout=timeout)
    if check and proc.returncode:
        raise RHError("git %s 失败：%s" % (" ".join(args[:2]), (proc.stderr or proc.stdout).strip()[-600:]))
    return proc


def _changed(co: Path, paths: List[str]) -> List[str]:
    out = _git(co, "status", "--porcelain", "-z", "--untracked-files=all", "--", *paths).stdout
    names = []
    entries = out.split("\0")
    i = 0
    while i < len(entries):
        row = entries[i]
        if not row:
            i += 1
            continue
        status, name = row[:2], row[3:]
        names.append(name)
        if "R" in status or "C" in status:
            i += 1  # the original name of a rename follows
        i += 1
    return names


def published_board_has(project: Path, marker: str) -> bool:
    """Check the last successful push, never the working tree of a dry run or failed export."""
    cfg = load(project)
    commit = (cfg.get("last_push") or {}).get("commit")
    if not commit:
        return False
    try:
        board = _git(Path(cfg["checkout"]), "show", "%s:%s/BOARD.md" % (commit, cfg["mirror"]),
                     check=False, timeout=4)
        return board.returncode == 0 and marker in board.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def _sync_remote(co: Path, branch: str) -> str:
    """Bring the checkout up to date without rewriting anything. Returns a short note."""
    current = _git(co, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if current != branch:
        raise RHError("枢纽检出当前在 %s 分支，配置要求 %s。请先切换：git -C %s switch %s" % (current, branch, co, branch))
    fetched = _git(co, "fetch", "origin", branch, check=False, timeout=180)
    if fetched.returncode:
        return "未能拉取远端（%s），按本地状态继续" % fetched.stderr.strip()[-200:]
    counts = _git(co, "rev-list", "--left-right", "--count", "HEAD...origin/" + branch).stdout.split()
    ahead, behind = (int(x) for x in counts) if len(counts) == 2 else (0, 0)
    if behind and not ahead:
        _git(co, "merge", "--ff-only", "origin/" + branch)
        return "已快进到远端最新（%d 个新提交）" % behind
    if behind and ahead:
        raise RHError("远端 %s 有 %d 个新提交，本地也有 %d 个未推送提交。请先在 %s 处理（通常是 git pull --rebase），"
                      "不要强推。" % (branch, behind, ahead, co))
    return ""


def push(project: Path, message: str = "", dry_run: bool = False, reason: str = "") -> Dict[str, Any]:
    """Export, scan, commit and push. One push at a time per project (the board pushes in the background)."""
    project = Path(project).resolve()
    with file_lock(project / ".research" / "locks" / "hub.lock"):
        return _push(project, message, dry_run, reason)


def after_in_background(project: Path, reason: str) -> None:
    """For the dashboard: a milestone push must not hold up the page."""
    import threading
    threading.Thread(target=after, args=(project, reason), name="rh-hub-push", daemon=True).start()


def _push(project: Path, message: str, dry_run: bool, reason: str) -> Dict[str, Any]:
    cfg = load(project)
    if not cfg:
        raise RHError("还没有配置公开仓库。先运行 rh hub setup --repo <GitHub 地址> --checkout <本机检出路径>（见 docs/RELAY.md）")
    co = Path(cfg["checkout"])
    note = "" if dry_run else _sync_remote(co, cfg["branch"])
    # Edits made while the exporter or network is busy should still trigger a reminder.
    record_digest, _ = _record_state(project)
    if cfg["export"] == "builtin":
        counts = export(project, co / cfg["mirror"], cfg)
    else:
        cmd = cfg["export"].replace("{project}", shlex.quote(str(project)))
        proc = subprocess.run(cmd, shell=True, cwd=str(co), capture_output=True, text=True, timeout=3600)
        if proc.returncode:
            raise RHError("导出命令失败（%s）：%s" % (cmd, (proc.stderr or proc.stdout).strip()[-800:]))
        counts = {"files": -1, "skipped": 0}
    files = _changed(co, cfg["paths"])
    bad = scan(co, files, cfg)
    result = {"repo": cfg["repo"], "branch": cfg["branch"], "changed": len(files), "blocked": bad, "note": note,
              "exported": counts, "commit": "", "pushed": False}
    if bad:
        raise RHError("以下文件不能公开，已停止，未提交任何内容：\n" + "\n".join("  %s：%s" % kv for kv in bad[:30]) +
                      "\n请把它们移出导出范围（或加入 .gitignore），再运行 rh hub push。")
    result["capacity"] = capacity.require_fit(capacity.inspect(co, paths=cfg["paths"]))
    if dry_run:
        return result
    if files:
        present = [x for x in cfg["paths"] if (co / x).exists() or _git(co, "ls-files", "--", x).stdout.strip()]
        _git(co, "add", "-A", "--", *present)
        staged = _git(co, "diff", "--cached", "--name-only", "-z").stdout.split("\0")
        extra = [n for n in staged if n and not any(n == p or n.startswith(p.rstrip("/") + "/") for p in cfg["paths"])]
        if extra:
            raise RHError("暂存区里还有枢纽范围外的文件（%s），请先在 %s 自行处理再推送" % ("、".join(extra[:5]), co))
        result["capacity"] = capacity.require_fit(capacity.inspect(co, staged=True))
        title = message.strip() or "同步课题 %s：%s" % (project.name, reason or "%d 个文件有更新" % len(files))
        _git(co, "commit", "-q", "-m", title[:200])
    elif cfg.get("pending_commit") != _git(co, "rev-parse", "HEAD").stdout.strip():
        return result
    # A byte-identical re-export can still have an unsent hub commit after a network error.
    head = _git(co, "rev-parse", "HEAD").stdout.strip()
    result["commit"] = _git(co, "rev-parse", "--short", "HEAD").stdout.strip()
    delay = 2
    for attempt in range(4):
        proc = _git(co, "push", "origin", "HEAD:" + cfg["branch"], check=False, timeout=300)
        if not proc.returncode:
            result["pushed"] = True
            break
        if attempt == 3 or "rejected" in proc.stderr:
            result["error"] = proc.stderr.strip()[-600:]
            break
        time.sleep(delay)
        delay *= 2
    state = read_json(project / CONFIG, {}) or {}
    if result["pushed"]:
        state.pop("pending_commit", None)
        state["last_push"] = {"at": now_iso(), "commit": result["commit"], "reason": reason or message,
                              "record_digest": record_digest}
        write_json(project / CONFIG, state)
    elif result.get("error"):
        state["pending_commit"] = head
        write_json(project / CONFIG, state)
        raise RHError("已在本机提交 %s，但推送失败：%s\n网络恢复后运行 rh hub push 重试（不要强推）。" %
                      (result["commit"], result["error"]))
    return result


def after(project: Path, reason: str) -> str:
    """Called at relay milestones. Never raises: a failed push must not undo the work."""
    try:
        cfg = load(project)
        if not cfg or not cfg.get("auto_push", True) or os.environ.get("RH_HUB_OFF"):
            return ""
        r = push(project, reason=reason)
        warning = "。" + capacity.describe(r["capacity"]) if r["capacity"]["near"] else ""
        if r.get("pushed"):
            return "已推送到 %s（%s）" % (cfg["repo"], r["commit"]) + warning
        return "公开仓库已是最新" + warning
    except Exception as exc:  # noqa: BLE001 - report, do not lose the milestone
        return "未能推送到公开仓库：%s。Gemini/Claude 暂时读不到最新内容，稍后运行 rh hub push。" % str(exc)[:400]


def _record_state(project: Path) -> Tuple[str, float]:
    """Compare the same filesystem across exports. Its clock may differ from the host's."""
    stamps = {}
    newest = 0.0
    research, exps = Path(project) / "research", Path(project) / "experiments"
    # Records only: run outputs under experiments/ can be huge and are not what the hub mirrors.
    files = list(research.rglob("*")) if research.is_dir() else []
    files += [f for pattern in ("*/*.json", "*/*.md") for f in exps.glob(pattern)] if exps.is_dir() else []
    for f in files:
        if "recycle" not in f.parts and f.is_file():
            info = f.stat()
            stamps[str(f.relative_to(project))] = (info.st_size, info.st_mtime_ns)
            newest = max(newest, info.st_mtime)
    return hashlib.sha256(json.dumps(stamps, sort_keys=True).encode()).hexdigest(), newest


def stale(project: Path) -> Optional[str]:
    """A plain reminder when research files changed after the last push."""
    cfg = load(project)
    if not cfg:
        return None
    if cfg.get("pending_commit"):
        return "上次提交尚未推送，运行 rh hub push 重试"
    previous = cfg.get("last_push") or {}
    last = parse_iso(previous.get("at"))
    if not last:
        return "公开仓库还没有推送过，Gemini/Claude 看不到本课题。运行 rh hub push"
    digest, newest = _record_state(project)
    # Older installations only have the push time until their next successful push.
    saved = previous.get("record_digest")
    changed = digest != saved if saved else newest > last.timestamp() + 1
    if changed:
        return "上次推送后课题有新变化（上次 %s）。阶段完成或收工前运行 rh hub push" % cfg["last_push"]["at"][:16]
    return None


def status(project: Path) -> Dict[str, Any]:
    cfg = load(project)
    if not cfg:
        return {"configured": False, "hint": "未配置公开仓库：rh hub setup --repo <GitHub 地址> --checkout <本机检出路径>"}
    out = dict(cfg, configured=True, reminder=stale(project) or "")
    co = Path(cfg["checkout"])
    if (co / ".git").exists():
        out["pending"] = len(_changed(co, cfg["paths"]))
        out["capacity"] = capacity.inspect(co)
    return out


# ─── replies pushed by cloud assistants ───────────────────────────────────

def fetch_inbox(project: Path, branch: str, prefix: str) -> List[Tuple[str, str]]:
    """Files under the inbox on another branch whose name starts with prefix: [(name, text)]."""
    cfg = load(project)
    if not cfg:
        raise RHError("还没有配置公开仓库（rh hub setup）")
    if not re.fullmatch(r"[\w./-]{1,120}", branch) or ".." in branch:
        raise RHError("分支名不合法")
    co = Path(cfg["checkout"])
    _git(co, "fetch", "origin", branch, timeout=180)
    listing = _git(co, "ls-tree", "-r", "--name-only", "FETCH_HEAD", "--", cfg["inbox"]).stdout.splitlines()
    rows = []
    for name in sorted(listing):
        base = Path(name).name
        if base.startswith(prefix) and base.endswith((".md", ".json", ".txt")):
            rows.append((name, _git(co, "show", "FETCH_HEAD:" + name).stdout))
    return rows


# ─── CLI ───────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh hub", description="公开仓库枢纽：把研究记录推到 GitHub，让 Gemini 网页版和 Claude 云端读到")
    s = p.add_subparsers(dest="action", required=True)
    st = s.add_parser("setup", help="登记公开仓库和本机检出")
    st.add_argument("--repo", required=True)
    st.add_argument("--checkout", required=True, help="本机上该仓库的 git 检出目录")
    st.add_argument("--mirror", default="", help="仓库内放课题镜像的相对目录")
    st.add_argument("--inbox", default="", help="仓库内云端助手写回复的相对目录")
    st.add_argument("--branch", default="main")
    st.add_argument("--paths", nargs="*", default=None, help="推送时暂存的仓库内路径，默认 mirror 和 inbox")
    st.add_argument("--export", default="builtin", help="builtin，或在检出目录执行的导出命令（{project} 会替换为课题路径）")
    st.add_argument("--no-auto-push", action="store_true", help="接力节点不自动推送")
    st.add_argument("--guarded", action="store_true", help="提示词只带公开约束")
    ps = s.add_parser("push", help="导出、检查、提交并推送")
    ps.add_argument("-m", "--message", default="")
    ps.add_argument("--dry-run", action="store_true", help="只导出和检查，不提交")
    s.add_parser("status", help="配置、上次推送、未推送的变化").add_argument("--json", action="store_true")
    lk = s.add_parser("links", help="打印给网页端的公开链接")
    lk.add_argument("line", nargs="?", default="")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    project = find_project()
    if args.action == "setup":
        cfg = setup(project, args.repo, args.checkout, args.mirror, args.inbox, args.branch, args.export,
                    args.paths, not args.no_auto_push, "guarded" if args.guarded else "open")
        print("已登记公开仓库 %s（分支 %s）。课题镜像：%s；云端回复目录：%s" % (cfg["repo"], cfg["branch"], cfg["mirror"], cfg["inbox"]))
        print("接力节点会%s推送。现在可以运行 rh hub push 做第一次同步。" % ("自动" if cfg["auto_push"] else "提醒你"))
    elif args.action == "push":
        r = push(project, args.message, args.dry_run, reason="手动同步")
        print(capacity.describe(r["capacity"]))
        if args.dry_run:
            print("检查通过：%d 个文件会进入下次提交，未提交。" % r["changed"])
        elif r["pushed"]:
            print("已推送 %s 到 %s（%s 分支，%d 个文件）。%s" % (r["commit"], r["repo"], r["branch"], r["changed"], r["note"]))
        else:
            print("没有新变化，公开仓库已是最新。%s" % r["note"])
    elif args.action == "status":
        r = status(project)
        if args.json:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        elif not r["configured"]:
            print(r["hint"])
        else:
            last = r.get("last_push") or {}
            if "capacity" in r:
                print(capacity.describe(r["capacity"]))
            print("公开仓库 %s（%s）\n上次推送 %s %s\n待推送文件 %s\n%s" % (
                r["repo"], r["branch"], last.get("at", "从未"), last.get("commit", ""), r.get("pending", "?"),
                r.get("reminder") or "没有未推送的变化"))
    else:
        rows = reading_list(project, args.line)
        print("\n".join("%s：%s" % kv for kv in rows) or "还没有配置公开仓库（rh hub setup）")
    return 0
