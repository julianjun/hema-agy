"""`lab doctor`: is this machine ready?  Offline by default; `--live` spends one tiny call per assistant."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

from .core import P, LabError, load_config, read_text, split_front
from . import ask, sync

RULE_LIMIT = 24000      # Antigravity truncates a single rule file beyond ~24,000 bytes
CODEX_LIMIT = 32 * 1024  # Codex reads AGENTS.md files up to project_doc_max_bytes (32 KiB by default)


def checks(p: P, live: bool = False) -> List[Tuple[str, str, str]]:
    """[(level, item, message)] with level in ok / warn / fail."""
    out: List[Tuple[str, str, str]] = []
    add = lambda lvl, item, msg: out.append((lvl, item, msg))  # noqa: E731
    v = sys.version_info
    add("ok" if v >= (3, 9) else "fail", "Python", "%d.%d" % (v.major, v.minor))
    code, _ = sync._git(p.root, "rev-parse", "--git-dir")
    _, branch = sync._git(p.root, "symbolic-ref", "--short", "HEAD")
    add("ok" if code == 0 else "fail", "Git", ("分支 %s" % branch.strip()) if code == 0 else "这里不是 git 仓库")
    code, url = sync._git(p.root, "remote", "get-url", load_config(p)["sync"].get("remote", "origin"))
    add("ok" if code == 0 else "warn", "GitHub 远程", url.strip() if code == 0 else "没配置，lab sync 只会本地提交")
    for name in ("AGENTS.md", "GEMINI.md"):
        size = len(read_text(p.root / name).encode("utf-8"))
        lvl = "ok" if 0 < size < RULE_LIMIT * 0.8 else ("warn" if 0 < size < RULE_LIMIT else "fail")
        add(lvl, name, "%d 字节（agy 单文件超过约 %d 字节会截断）" % (size, RULE_LIMIT) if size else "缺失")
    total = len(read_text(p.root / "AGENTS.md").encode("utf-8"))
    add("ok" if total < CODEX_LIMIT else "warn", "Codex 规则总量", "%d / %d 字节" % (total, CODEX_LIMIT))
    skills = sorted((p.root / ".agents" / "skills").glob("*/SKILL.md"))
    bad = []
    for s in skills:
        meta, _ = split_front(read_text(s))
        if not meta.get("name") or not meta.get("description"):
            bad.append(s.parent.name)
    add("ok" if skills and not bad else "fail", "技能", "%d 个（.agents/skills，Codex 和 agy 都会读）%s"
        % (len(skills), ("；缺 name/description：" + ", ".join(bad)) if bad else ""))
    ign = read_text(p.root / ".gitignore")
    missing = [x for x in ("/runs/", "/data/", "/.lab/") if x not in ign]
    add("ok" if not missing else "fail", ".gitignore", "本机目录不上传" if not missing else "缺少 %s" % ", ".join(missing))
    try:
        c = sync.capacity(p)
        ratio = max(c["files"] / c["max_files"], c["bytes"] / c["max_bytes"])
        add("ok" if ratio < c["warn_ratio"] else "warn", "仓库容量",
            "%d 个文件，%.1f MB（上限 5,000 / 100 MB）" % (c["files"], c["bytes"] / 1e6))
    except LabError as exc:
        add("warn", "仓库容量", str(exc))
    for cli, jobs in (("gemini", ("default", "plan")), ("codex", ("default", "search"))):
        cfg = load_config(p)[cli]
        exe = ask.which(cfg.get("bin", "agy" if cli == "gemini" else "codex"))
        if not exe:
            add("warn", cli, "没找到命令 %s（服务器上要装好并登录）" % cfg.get("bin"))
            continue
        try:
            ver = subprocess.run([exe, "--version"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                 timeout=20).stdout.strip().splitlines()[:1]
        except (OSError, subprocess.TimeoutExpired):
            ver = []
        add("ok", cli, "%s %s" % (exe, ver[0] if ver else ""))
        for job in jobs:
            try:
                m = ask.resolve(p, cli, job)
                add("ok", "%s·%s" % (cli, job), "%s（effort %s，来源 %s）" % (m["model"], m["effort"], m["source"]))
            except LabError as exc:
                add("fail", "%s·%s" % (cli, job), str(exc))
        if cli == "gemini":
            caps = ask.help_text(exe)
            seen = [f for f in ("--model", "--effort", "--output-format", "--input-format", "--mode") if f in caps]
            add("ok" if "--model" in seen else "warn", "agy 参数", "支持：%s" % (", ".join(seen) or "（读不到 --help）"))
    if live:
        for cli in ("gemini", "codex"):
            try:
                if cli == "gemini":
                    res = ask.ask_gemini(p, "ask", None, "只回答两个字：收到", by="doctor")
                else:
                    res = ask.ask_codex(p, "ask", None, "只回答两个字：收到", by="doctor")
                add("ok" if res["status"] == "ok" else "fail", "%s 真实调用" % cli,
                    "%s · %s · %s" % (res["status"], res.get("model"), (res.get("error") or res.get("answer", ""))[:120]))
            except LabError as exc:
                add("fail", "%s 真实调用" % cli, str(exc))
    return out


def render(rows: List[Tuple[str, str, str]]) -> str:
    icon = {"ok": "✓", "warn": "!", "fail": "✗"}
    return "\n".join("%s %-14s %s" % (icon[l], i, m) for l, i, m in rows)
