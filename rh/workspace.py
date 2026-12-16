"""Project scaffold: init / adopt an existing messy folder / hygiene check.

Safety: adoption never deletes anything and never moves code, checkpoints,
data or run outputs.  Only documents/figures/papers are moved (with an undo
log); everything else is registered or proposed as a reviewed task.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__, ledger, records
from .util import (RH_HOME, RHError, atomic_write, now_iso, read_doc, read_json, rel, write_json)

TEMPLATES = Path(__file__).resolve().parent / "templates"
BEGIN, END = "<!-- rh:begin -->", "<!-- rh:end -->"

STD_DIRS = [
    "baselines", "src", "configs", "scripts", "experiments", "scratch",
    "research/tasks", "research/questions", "research/observations", "research/hypotheses", "research/ideas",
    "research/decisions", "research/baselines", "research/method", "research/lit", "research/notes",
    "research/findings", "research/pains", "research/playbook",
    ".research/handoffs", ".research/locks", ".research/cache",
]
ROOT_ALLOW = {
    "AGENTS.md", "GEMINI.md", "CLAUDE.md", "README.md", "README", "README_CN.md", "LICENSE", "LICENSE.md",
    ".gitignore", ".gitattributes", "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt",
    "requirements-dev.txt", "environment.yml", "environment.yaml", "Makefile", "Dockerfile", ".dockerignore",
    ".git", ".research", "research", "baselines", "src", "configs", "scripts", "experiments", "scratch",
    "data", "checkpoints", "notebooks", "docs", "tests", ".agents", ".claude", ".codex", ".gemini",
    ".vscode", ".idea", ".env.example", ".pre-commit-config.yaml", ".python-version", "uv.lock", "poetry.lock",
}
CKPT_EXT = {".pt", ".pth", ".ckpt", ".safetensors", ".onnx", ".h5", ".pkl", ".bin", ".npz", ".npy", ".engine"}
DATA_EXT = {".nii", ".gz", ".dcm", ".mha", ".mhd", ".nrrd", ".tif", ".tiff", ".zip", ".tar", ".tgz", ".7z", ".hdf5", ".lmdb", ".parquet"}
DOC_EXT = {".md", ".txt", ".docx", ".doc", ".pptx", ".rtf"}
FIG_EXT = {".png", ".jpg", ".jpeg", ".svg", ".gif", ".webp"}
CODE_EXT = {".py", ".sh", ".ipynb", ".cpp", ".cu", ".c", ".h"}
CFG_EXT = {".yaml", ".yml", ".json", ".toml", ".cfg", ".ini"}
RUN_DIRS = {"logs", "log", "outputs", "output", "runs", "wandb", "lightning_logs", "results", "work_dirs",
            "exp", "exps", "experiment", "saved_models", "ckpt", "ckpts", "tensorboard", "tb_logs", "mlruns"}
DATA_DIRS = {"data", "dataset", "datasets", "raw", "processed", "images", "labels", "masks"}


# ─── managed blocks ────────────────────────────────────────────────────────

def upsert_block(path: Path, block: str, comment_style: str = "html") -> str:
    """Insert or replace the managed block; never touch user content outside it."""
    if comment_style == "hash":
        begin, end = "# >>> research-harness >>>", "# <<< research-harness <<<"
        body = block.strip("\n")
        if not body.startswith(begin):
            body = begin + "\n" + body + "\n" + end
    else:
        begin, end = BEGIN, END
        body = "%s\n%s\n%s" % (begin, block.strip("\n"), end)
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    if begin in old and end in old:
        pre, rest = old.split(begin, 1)
        _, post = rest.split(end, 1)
        new = pre + body + post
        action = "updated"
    else:
        new = (old.rstrip("\n") + "\n\n" if old.strip() else "") + body + "\n"
        action = "created" if not old else "appended"
    if new != old:
        atomic_write(path, new)
    else:
        action = "unchanged"
    return action


# ─── init ──────────────────────────────────────────────────────────────────

def _preexisting(project: Path) -> List[Path]:
    out = []
    for p in sorted(project.iterdir()):
        if p.name in ROOT_ALLOW or p.name.startswith(".rh") or p.name == ".DS_Store":
            continue
        out.append(p)
    return out


def init(project: Path, title: Optional[str] = None, *, confirm_batches=False) -> Dict[str, Any]:
    project = Path(project).resolve()
    project.mkdir(parents=True, exist_ok=True)
    existing = [] if (project / ".research/project.json").is_file() else _preexisting(project)
    report: Dict[str, Any] = {"project": str(project), "created": [], "blocks": {}, "adoption_needed": bool(existing)}
    for d in STD_DIRS:
        p = project / d
        if not p.exists():
            p.mkdir(parents=True)
            report["created"].append(d + "/")
    keep = project / "scratch" / ".gitkeep"
    if not keep.exists():
        atomic_write(keep, "")
    pj = project / "research" / "project.md"
    if not pj.exists():
        t = (TEMPLATES / "project.md").read_text(encoding="utf-8").replace("{title}", title or project.name)
        atomic_write(pj, t)
        report["created"].append("research/project.md")
    sh = project / "research" / "shared.md"
    if not sh.exists():
        shutil.copyfile(TEMPLATES / "shared.md", sh)
        report["created"].append("research/shared.md")
    from . import constraints, findings
    if not (project / "research" / "CONSTRAINTS.md").exists():
        constraints.render(project)
        report["created"].append("research/CONSTRAINTS.md")
    if not (project / "research" / "HUMAN_FOCUS.md").exists():
        findings.render_focus(project)
        report["created"].append("research/HUMAN_FOCUS.md")
    rules = (TEMPLATES / "agents_block.md").read_text(encoding="utf-8")
    report["blocks"]["AGENTS.md"] = upsert_block(project / "AGENTS.md", rules)
    report["blocks"]["GEMINI.md"] = upsert_block(project / "GEMINI.md", rules)
    report["blocks"]["CLAUDE.md"] = upsert_block(
        project / "CLAUDE.md", "@AGENTS.md\n\n（Claude Code：本课题规则见 AGENTS.md，以上为导入。）")
    report["blocks"][".gitignore"] = upsert_block(
        project / ".gitignore", (TEMPLATES / "gitignore_block.txt").read_text(encoding="utf-8"), "hash")
    meta_path = project / ".research" / "project.json"
    meta = read_json(meta_path, {}) or {}
    meta.setdefault("name", title or project.name)
    meta.setdefault("created", now_iso())
    meta["rh_version"] = __version__
    meta["harness_path"] = str(RH_HOME)
    if confirm_batches:
        meta["confirm_batches"] = True
    if meta.get("confirm_batches"):
        report["confirm_batches"] = True
    write_json(meta_path, meta)
    if existing:
        plan = scan(project)
        report["adoption_plan"] = rel(project / "research" / "ADOPTION_PLAN.md", project)
        report["adoption_summary"] = {k: sum(1 for o in plan["ops"] if o["op"] == k)
                                      for k in ("move", "register", "import", "review", "leave")}
    return report


# ─── adoption (existing messy folder) ──────────────────────────────────────

def _dir_profile(p: Path, limit: int = 3000) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    n = 0
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__", "venv", ".venv")]
        for f in files:
            ext = Path(f).suffix.lower()
            counts[ext] = counts.get(ext, 0) + 1
            n += 1
            if n >= limit:
                return counts
    return counts


def _looks_like_paper_repo(p: Path) -> bool:
    for name in ("README.md", "README.rst", "README"):
        f = p / name
        if f.is_file():
            try:
                t = f.read_text(encoding="utf-8", errors="ignore")[:20000].lower()
            except OSError:
                return False
            return bool(re.search(r"arxiv|official (pytorch )?implementation|cvpr|iccv|eccv|neurips|iclr|miccai|aaai|paper", t))
    return False


def classify(project: Path, p: Path) -> Dict[str, Any]:
    name = p.name
    r = rel(p, project)
    if p.is_symlink():
        return {"path": r, "op": "leave", "reason": "符号链接，保持原样"}
    if p.is_dir():
        low = name.lower()
        if (p / ".git").exists():
            if _looks_like_paper_repo(p):
                return {"path": r, "op": "review", "dest": "baselines/%s" % name,
                        "reason": "疑似外部论文官方代码（嵌套 git 仓库），建议移入 baselines/ 并用补丁管理改动"}
            return {"path": r, "op": "review", "reason": "嵌套 git 仓库，用途不明，请人类确认"}
        if low in RUN_DIRS or low.startswith(("ckpt", "checkpoint", "run_", "exp_", "output")):
            return {"path": r, "op": "import", "reason": "疑似历史运行输出：登记为 legacy 实验（不移动、不删除）"}
        prof = _dir_profile(p)
        total = sum(prof.values()) or 1
        data_n = sum(v for k, v in prof.items() if k in DATA_EXT or k in FIG_EXT)
        ckpt_n = sum(v for k, v in prof.items() if k in CKPT_EXT)
        code_n = sum(v for k, v in prof.items() if k in CODE_EXT)
        if low in DATA_DIRS or data_n / total > 0.6:
            return {"path": r, "op": "register", "kind": "data", "reason": "数据目录：登记，不移动"}
        if ckpt_n and ckpt_n / total > 0.3:
            return {"path": r, "op": "register", "kind": "checkpoints", "reason": "权重目录：登记，不移动"}
        if code_n / total > 0.3:
            return {"path": r, "op": "review", "dest": "src/ 或 baselines/",
                    "reason": "代码目录：移动可能破坏 import/相对路径，交给 Sol 在任务中重构并冒烟测试"}
        doc_n = sum(v for k, v in prof.items() if k in DOC_EXT or k == ".pdf")
        if doc_n / total > 0.6:
            return {"path": r, "op": "move", "dest": "research/notes/legacy/%s" % name, "reason": "文档/笔记目录"}
        return {"path": r, "op": "review", "reason": "混合内容，请人类确认"}
    ext = p.suffix.lower()
    if ext in CKPT_EXT or (p.stat().st_size > 50 * 1024 * 1024 and ext not in DOC_EXT):
        return {"path": r, "op": "register", "kind": "checkpoint" if ext in CKPT_EXT else "large-file",
                "reason": "权重/大文件：登记，不移动（如需归位请人类手动移到 checkpoints/）"}
    if ext in DATA_EXT:
        return {"path": r, "op": "register", "kind": "data", "reason": "数据/压缩包：登记，不移动"}
    if ext == ".pdf":
        return {"path": r, "op": "move", "dest": "research/lit/pdfs/%s" % name, "reason": "论文 PDF"}
    if ext in DOC_EXT:
        return {"path": r, "op": "move", "dest": "research/notes/legacy/%s" % name, "reason": "旧笔记/文档"}
    if ext in FIG_EXT:
        return {"path": r, "op": "move", "dest": "research/notes/legacy/figures/%s" % name, "reason": "散落图片"}
    if ext in CODE_EXT:
        dest = "scripts/" if re.match(r"(train|eval|test|infer|run|launch|sweep)", name.lower()) else "src/"
        return {"path": r, "op": "review", "dest": dest + name,
                "reason": "根目录代码：移动可能破坏 import，交给 Sol 重构后再移"}
    if ext in CFG_EXT:
        return {"path": r, "op": "review", "dest": "configs/" + name, "reason": "根目录配置：可能被脚本按路径引用"}
    if ext in (".log", ".out", ".err"):
        return {"path": r, "op": "move", "dest": "research/notes/legacy/logs/%s" % name, "reason": "散落日志"}
    return {"path": r, "op": "leave", "reason": "未识别类型，保持原样"}


def scan(project: Path) -> Dict[str, Any]:
    project = Path(project).resolve()
    ops = [classify(project, p) for p in _preexisting(project)]
    for o in ops:
        if o["op"] == "move" and (project / o["dest"]).exists():
            o["op"] = "review"
            o["reason"] += "（目标已存在，避免覆盖）"
    plan = {"created": now_iso(), "status": "proposed", "ops": ops}
    write_json(project / ".research" / "adoption_plan.json", plan)
    atomic_write(project / "research" / "ADOPTION_PLAN.md", render_plan(plan))
    return plan


def render_plan(plan: Dict[str, Any]) -> str:
    names = {"move": "移动（仅文档/图片/PDF，可撤销）", "register": "登记为资产（不移动）",
             "import": "导入为 legacy 实验（不移动）", "review": "需人类/Sol 确认（不自动处理）", "leave": "保持原样"}
    L = ["# 目录接管计划（ADOPTION_PLAN）", "",
         "> 由 `rh init` 扫描生成。**不会删除任何文件；代码、权重、数据、运行输出都不会被移动。**",
         "> 确认无误后由人类执行：`rh init --apply-plan`；撤销：`rh init --undo-adoption`。", ""]
    for op in ("move", "register", "import", "review", "leave"):
        items = [o for o in plan["ops"] if o["op"] == op]
        if not items:
            continue
        L += ["## %s（%d）" % (names[op], len(items)), "", "| 路径 | 建议去向 | 理由 |", "|---|---|---|"]
        for o in items:
            L.append("| `%s` | %s | %s |" % (o["path"], ("`%s`" % o["dest"]) if o.get("dest") else "—", o["reason"]))
        L.append("")
    return "\n".join(L)


def apply_plan(project: Path) -> Dict[str, Any]:
    project = Path(project).resolve()
    records.require_human("执行目录接管计划")
    plan = read_json(project / ".research" / "adoption_plan.json")
    if not plan:
        raise RHError("no adoption plan; run `rh init` first")
    if plan.get("status") == "applied":
        raise RHError("adoption plan already applied (undo with `rh init --undo-adoption`)")
    in_git = (project / ".git").exists()
    log: List[Dict[str, Any]] = []
    artifacts = read_json(project / ".research" / "artifacts.json", []) or []
    review_items = []
    for o in plan["ops"]:
        src = project / o["path"]
        if o["op"] == "move" and src.exists():
            dst = project / o["dest"]
            if dst.exists():
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            used_git = False
            if in_git:
                r = subprocess.run(["git", "-C", str(project), "mv", o["path"], o["dest"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                used_git = r.returncode == 0
            if not used_git:
                shutil.move(str(src), str(dst))
            log.append({"op": "move", "src": o["path"], "dst": o["dest"], "git": used_git})
        elif o["op"] == "register":
            if not any(a.get("path") == o["path"] for a in artifacts):
                artifacts.append({"path": o["path"], "kind": o.get("kind", "artifact"), "registered": now_iso()})
                log.append({"op": "register", "path": o["path"]})
        elif o["op"] == "import":
            meta = ledger.import_legacy(project, o["path"])
            log.append({"op": "import", "path": o["path"], "exp": meta["id"]})
        elif o["op"] == "review":
            review_items.append(o)
    write_json(project / ".research" / "artifacts.json", artifacts)
    if review_items:
        body_lines = ["- `%s` → %s：%s" % (o["path"], o.get("dest", "?"), o["reason"]) for o in review_items]
        tid, _ = records.create(project, "task", "整理接管时遗留的代码与配置（先只读梳理依赖，再重构）",
                                fields={"owner": "codex_coder", "write_scope": [], "related": []})
        records.update(project, tid, log="待确认条目：\n" + "\n".join(body_lines))
        log.append({"op": "task", "task": tid})
    plan["status"] = "applied"
    plan["applied"] = now_iso()
    write_json(project / ".research" / "adoption_plan.json", plan)
    write_json(project / ".research" / "adoption_log.json", {"applied": now_iso(), "ops": log})
    return {"applied": len(log), "ops": log}


def undo_adoption(project: Path) -> Dict[str, Any]:
    project = Path(project).resolve()
    data = read_json(project / ".research" / "adoption_log.json")
    if not data:
        raise RHError("nothing to undo (no adoption log)")
    undone = []
    for o in reversed(data.get("ops", [])):
        if o["op"] == "move":
            src, dst = project / o["src"], project / o["dst"]
            if dst.exists() and not src.exists():
                if o.get("git"):
                    subprocess.run(["git", "-C", str(project), "mv", o["dst"], o["src"]],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if dst.exists():
                    src.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(dst), str(src))
                undone.append(o)
    plan = read_json(project / ".research" / "adoption_plan.json", {}) or {}
    plan["status"] = "undone"
    write_json(project / ".research" / "adoption_plan.json", plan)
    os.replace(project / ".research" / "adoption_log.json", project / ".research" / ("adoption_log.undone-%s.json" % now_iso().replace(":", "")))
    return {"undone": len(undone), "note": "登记与 legacy 实验记录保留（它们不改动原文件）"}


# ─── hygiene check ─────────────────────────────────────────────────────────

def check(project: Path) -> List[Dict[str, str]]:
    project = Path(project).resolve()
    issues: List[Dict[str, str]] = []

    def add(level: str, msg: str) -> None:
        issues.append({"level": level, "msg": msg})

    registered = {a.get("path") for a in (read_json(project / ".research" / "artifacts.json", []) or [])}
    registered |= {m.get("legacy_path") for m in ledger.list_exps(project) if m.get("legacy_path")}
    plan = read_json(project / ".research" / "adoption_plan.json", {}) or {}
    pending_review = {o.get("path") for o in plan.get("ops", []) if o.get("op") == "review"} if plan.get("status") == "applied" else set()
    for p in _preexisting(project):
        if p.name in registered:
            continue
        if p.name in pending_review:
            add("info", "待整理：%s（已交给接入审查任务处理，见 rh task list）" % p.name)
            continue
        add("warn", "根目录杂物：%s（临时文件放 scratch/，正式代码放 src/ 或 scripts/）" % p.name)
    sh = project / "research" / "shared.md"
    if sh.is_file() and len(sh.read_text(encoding="utf-8").splitlines()) > 150:
        add("warn", "research/shared.md 超过 150 行：全局共识要精简，细节下沉到任务文件")
    pj = project / "research" / "project.md"
    if pj.is_file():
        meta, _ = read_doc(pj)
        rq = meta.get("research_questions") or []
        if len(rq) > 2:
            add("warn", "research_questions 有 %d 条（建议 ≤2；其余作为子问题/消融）" % len(rq))
    else:
        add("error", "缺少 research/project.md（运行 rh init）")
    for m in ledger.list_exps(project):
        if m.get("status") == "malformed":
            add("error", "%s 缺少或损坏 meta.json" % m["_dir"])
    for m in ledger.refresh_all(project):
        if m.get("status") == "lost":
            add("warn", "%s 运行丢失（进程消失无退出码）" % m["id"])
    for d in ledger.review_debt(project):
        add("warn", "复盘债：%s（%s）结束 %sh 仍无结论" % (d["id"], d["status"], d["age_hours"]))
    known = set()
    for kind in records.KINDS:
        for r in records.list_records(project, kind, include_deleted=True):
            known.add(r["id"])
            if r.get("status") == "malformed":
                add("error", "%s frontmatter 解析失败：%s" % (r["_path"], r.get("error")))
    known |= {m["id"] for m in ledger.list_exps(project)}
    from .inquiry import external_sources
    known.update(external_sources(project))
    for kind in records.KINDS:
        for r in records.list_records(project, kind):
            for field, ref in records.refs_in(r):
                if ref.startswith("CARD:"):
                    continue
                if ref not in known:
                    add("warn", "%s.%s 引用了不存在的 %s" % (r["id"], field, ref))
    if (project / ".git").exists():
        try:
            out = subprocess.run(["git", "-C", str(project), "ls-files", "-z"], stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, timeout=30).stdout.decode("utf-8", "replace")
            for f in filter(None, out.split("\0")):
                fp = project / f
                if fp.suffix.lower() in CKPT_EXT:
                    add("warn", "权重文件被 git 跟踪：%s" % f)
                elif fp.is_file() and fp.stat().st_size > 20 * 1024 * 1024:
                    add("warn", "大文件被 git 跟踪（>20MB）：%s" % f)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return issues
