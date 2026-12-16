"""`rh doctor`: environment self-check.

Default checks are offline and side-effect free (apart from a scratch project under the cache dir
used for the dashboard self-test). `--live` performs one real read-only handshake per tier
(`rh call` with a trivial prompt, recorded in the scratch project's handoffs); `--net` probes the
literature APIs.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import socket
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__, config
from .util import RH_HOME, RHError, find_project, now_iso

PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"
SYM = {PASS: "✅", WARN: "⚠️ ", FAIL: "❌", INFO: "ℹ️ "}
MANIFEST_NAME = ".research-harness.tsv"
HANDSHAKE = "RH_OK"


class Doctor:
    def __init__(self) -> None:
        self.items: List[Dict[str, Any]] = []

    def add(self, section: str, level: str, msg: str, **extra: Any) -> None:
        self.items.append(dict(section=section, level=level, msg=msg, **extra))

    @property
    def failed(self) -> bool:
        return any(i["level"] == FAIL for i in self.items)


def skills_in_repo() -> List[str]:
    d = RH_HOME / "skills"
    return sorted(p.parent.name for p in d.glob("*/SKILL.md"))


def skill_locations(project: Optional[Path]) -> List[Dict[str, Any]]:
    home = Path.home()
    locs = [
        {"label": "codex 全局", "path": Path(os.environ.get("RH_CODEX_SKILLS_DIR", str(home / ".agents" / "skills")))},
        {"label": "claude 全局", "path": Path(os.environ.get("RH_CLAUDE_SKILLS_DIR", str(home / ".claude" / "skills")))},
        {"label": "antigravity 全局", "path": Path(os.environ.get("RH_AGY_SKILLS_DIR", str(home / ".gemini" / "config" / "skills")))},
    ]
    base = project or Path.cwd()
    locs += [{"label": "项目 .agents/skills（codex + agy）", "path": base / ".agents" / "skills"},
             {"label": "项目 .claude/skills", "path": base / ".claude" / "skills"}]
    return locs


def check_skill_links(doc: Doctor, project: Optional[Path]) -> None:
    names = skills_in_repo()
    doc.add("skills", PASS if len(names) >= 13 else WARN, "仓库内 Skill：%d 个" % len(names))
    if project:
        from .skillcopy import SOURCE, inventory
        folder = project / ".codex/skills/research-harness"
        if folder.exists() or (folder.parent / ".research-harness.json").exists():
            try:
                if inventory(folder) == inventory(SOURCE):
                    doc.add("skills", PASS, "Codex 项目副本与源码一致")
                else:
                    doc.add("skills", WARN, "Codex 项目副本有差异。重跑项目安装并检查本地修改")
            except (ValueError, OSError) as exc:
                doc.add("skills", WARN, str(exc))
    seen: Dict[str, List[str]] = {}
    any_installed = False
    for loc in skill_locations(project):
        d = loc["path"]
        if not d.is_dir():
            continue
        ours, broken, foreign = [], [], []
        for n in names:
            p = d / n
            if p.is_symlink():
                raw = Path(os.readlink(p))
                raw = raw if raw.is_absolute() else (p.parent / raw)
                points_here = Path(os.path.abspath(raw)) == RH_HOME / "skills" / n or \
                    Path(os.path.realpath(p)) == (RH_HOME / "skills" / n).resolve()
                if not points_here:
                    foreign.append(n)
                elif not p.exists():
                    broken.append(n)  # our link, but the repository moved or the skill was renamed
                else:
                    ours.append(n)
            elif p.exists():
                foreign.append(n)
        if not (ours or broken or foreign):
            continue
        any_installed = True
        for n in ours:
            seen.setdefault(n, []).append(loc["label"])
        level = FAIL if broken else (WARN if foreign or len(ours) < len(names) else PASS)
        msg = "%s（%s）：%d/%d 个指向本仓库" % (loc["label"], d, len(ours), len(names))
        if broken:
            msg += "；断链 %s（重新运行 tools/install.sh）" % ", ".join(broken)
        if foreign:
            msg += "；同名但不是本仓库的 %s（未改动）" % ", ".join(foreign)
        doc.add("skills", level, msg)
        if (d / MANIFEST_NAME).is_file():
            doc.add("skills", INFO, "%s 有安装清单 %s" % (loc["label"], MANIFEST_NAME))
    if not any_installed:
        doc.add("skills", WARN, "未发现已安装的 Skill：bash tools/install.sh --target all --scope project")
    dup_codex = [n for n, ls in seen.items() if "codex 全局" in ls and any(l.startswith("项目 .agents") for l in ls)]
    if dup_codex:
        doc.add("skills", WARN, "同一 Skill 同时装在全局与项目 .agents/skills，Codex 会显示两份：%s" % ", ".join(dup_codex[:4]))


def check_cli(doc: Doctor, cfg: Dict[str, Any]) -> None:
    from .bridges import agy as agy_t
    from .bridges import codex as codex_t

    for name in ("agy", "codex"):
        ccfg = (cfg.get("clis") or {}).get(name) or {}
        binary = ccfg.get("bin", name)
        path = config.resolve_cli_bin(binary)
        if not path:
            doc.add("cli", WARN, "%s 未找到（%s）：对应档位不可用；设置 RH_%s_BIN 或安装后重试" % (name, binary, name.upper()))
            continue
        if name == "codex":
            v = codex_t.version(path)
            need = ccfg.get("min_version")
            if v and need and codex_t.version_tuple(v) < codex_t.version_tuple(need):
                doc.add("cli", FAIL, "codex %s < %s（需要 codex exec --json / --output-last-message）" % (v, need))
            else:
                doc.add("cli", PASS if v else WARN, "codex %s（%s）" % (v or "版本未知", path))
        else:
            caps = agy_t.capabilities(path)
            if not caps.get("_help_available"):
                doc.add("cli", WARN, "agy 在 %s，但 `agy --help` 无输出：无法探测参数，调用时按文档默认参数" % path)
                continue
            transport = "stream-json" if caps.get("--input-format") else "print-json"
            missing = [f for f in ("--output-format", "--model") if not caps.get(f)]
            doc.add("cli", FAIL if missing else PASS, "agy（%s）传输方式：%s%s" % (
                path, transport, ("；缺少参数 %s" % ", ".join(missing)) if missing else ""))
            agent = ccfg.get("readonly_agent")
            if agent and agy_t.readonly_agent_installed(agent, path):
                doc.add("cli", PASS, "agy 只读 agent 档案 %s 已启用" % agent)
            elif caps.get("--mode"):
                doc.add("cli", PASS, "agy 只读保护：--mode plan%s + 快照越界检测" % (" --sandbox" if caps.get("--sandbox") else ""))
            else:
                doc.add("cli", FAIL, "agy 既没有可用的只读 agent 档案也没有 --mode：无法保证只读")


def check_tiers(doc: Doctor, cfg: Dict[str, Any]) -> None:
    for t in config.TIERS:
        try:
            s = config.tier_settings(cfg, t)
        except RHError as exc:
            doc.add("tiers", FAIL, "%s：%s" % (t, exc))
            continue
        by = s["model_resolved_by"]
        level = PASS if by in ("listing", "env", "cli-flag") else (WARN if by == "fallback-unlisted" else INFO)
        note = {"listing": "已在 CLI 模型列表中确认", "env": "来自环境变量", "config": "来自 models.yaml，未经列表确认（用 --live 验证）",
                "fallback-unlisted": "无法列出模型，使用首选 ID（用 --live 验证）"}.get(by, by)
        doc.add("tiers", level, "%s（%s）→ %s · effort=%s · %s%s%s" % (
            t, s["persona"], s["model"], s["effort"], s["access"], "（禁止写）" if s["write_forbidden"] else "",
            "" if level == PASS else "；" + note),
            model=s["model"], resolved_by=by, note=note)


def check_path(doc: Doctor) -> None:
    p = config.resolve_cli_bin("rh")
    if not p:
        doc.add("install", WARN, "rh 不在 PATH：bash tools/install.sh 会链接到 ~/.local/bin/rh（并确认 ~/.local/bin 在 PATH 中）")
    elif Path(os.path.realpath(p)) == (RH_HOME / "bin" / "rh").resolve():
        doc.add("install", PASS, "rh → %s" % p)
    else:
        doc.add("install", WARN, "PATH 中的 rh（%s）不是本仓库的版本" % p)


def scratch_project() -> Path:
    d = config.CACHE_DIR / "doctor" / "project"
    (d / ".research").mkdir(parents=True, exist_ok=True)
    (d / "research").mkdir(parents=True, exist_ok=True)
    return d


def check_dashboard(doc: Doctor, project: Optional[Path]) -> None:
    from .dashboard import server

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = server.main(["--project", str(project or scratch_project()), "--port", "0", "--check"])
    doc.add("dashboard", PASS if rc == 0 else FAIL, "看板自检：%s" % ((out.getvalue() + err.getvalue()).strip() or rc))
    port = int(os.environ.get("RH_DASH_PORT", "8765"))
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        doc.add("dashboard", PASS, "默认端口 %d 可用" % port)
    except OSError:
        doc.add("dashboard", WARN, "端口 %d 已被占用（可能看板已在运行）；可用 rh dash --port <其它端口>" % port)
    finally:
        s.close()


def check_project(doc: Doctor, project: Optional[Path]) -> None:
    if not project:
        doc.add("project", INFO, "当前目录不在课题内（rh init 初始化）")
        return
    from . import status

    try:
        st = status.compute(project, refresh=False)
        nxt = st["next"]["hint"] if st["next"] else "全部阶段完成"
        doc.add("project", PASS, "课题 %s（%s）；下一步：%s" % (st["title"] or "(未命名)", project, nxt))
    except Exception as exc:  # report, never crash the doctor
        doc.add("project", FAIL, "课题状态读取失败：%s" % exc)
    from .workspace import BEGIN

    for f in ("AGENTS.md", "GEMINI.md", "CLAUDE.md"):
        p = project / f
        ok = p.is_file() and BEGIN in p.read_text(encoding="utf-8", errors="replace")
        doc.add("project", PASS if ok else WARN, "%s 受管区块%s" % (f, "存在" if ok else "缺失（rh init 可补写）"))


def check_net(doc: Doctor) -> None:
    from .lit import sources

    for src in sources.SOURCES:
        try:
            r = sources.search(src, "image segmentation", limit=1)
        except Exception as exc:
            doc.add("net", WARN, "%s：%s" % (src, exc))
            continue
        st = r["status"]
        level = PASS if st in ("ok", "empty") else WARN
        hint = {"blocked": "被拒绝（代理/防火墙/反爬页）", "rate_limited": "限流（稍后重试或配置 API key）",
                "network_error": "网络错误"}.get(st, st)
        doc.add("net", level, "%s：%s" % (src, "可用" if level == PASS else hint))


def check_live(doc: Doctor, cfg: Dict[str, Any], timeout: float) -> None:
    from . import bridges

    proj = scratch_project()
    for t in config.TIERS:
        cli = cfg["tiers"][t]["cli"]
        if not config.resolve_cli_bin(((cfg.get("clis") or {}).get(cli) or {}).get("bin", cli)):
            doc.add("live", WARN, "%s：跳过（%s 未安装）" % (t, cli))
            continue
        try:
            meta = bridges.call(cli, t, "Reply with exactly the single word %s and nothing else." % HANDSHAKE,
                                project=proj, purpose="consult", timeout=timeout, caller="doctor")
        except RHError as exc:
            doc.add("live", FAIL, "%s：%s" % (t, exc))
            continue
        resp_p = proj / meta["handoff_dir"] / "response.md" if meta.get("handoff_dir") else None
        resp = resp_p.read_text(encoding="utf-8", errors="replace") if resp_p and resp_p.is_file() else ""
        ok = meta.get("status") == "ok" and HANDSHAKE in resp
        problems = []
        if meta.get("access") != "read-only":
            problems.append("访问模式不是只读")
        if meta.get("scope_violations") or meta.get("changed_files"):
            problems.append("只读握手期间有文件改动：%s" % ", ".join((meta.get("scope_violations") or meta.get("changed_files"))[:3]))
        level = PASS if ok and not problems else FAIL
        fb_note = ("；" + meta["warning"]) if (ok and meta.get("warning")) else ""
        doc.add("live", level, "%s → %s（%s）%s" % (
            t, meta.get("model"), meta.get("status"), ("；" + "；".join(problems)) if problems else
            (fb_note if ok else "；回复中没有 %s：%s" % (HANDSHAKE, (meta.get("error") or resp)[:160]))),
            handoff=meta.get("id"))


def run(live: bool = False, net: bool = False, timeout: float = 180.0) -> Doctor:
    doc = Doctor()
    v = sys.version_info
    doc.add("python", PASS if v >= (3, 9) else FAIL, "Python %d.%d.%d（需要 ≥3.9，仅标准库）" % (v[0], v[1], v[2]))
    doc.add("python", INFO, "research-harness %s @ %s" % (__version__, RH_HOME))
    project = find_project(required=False)
    try:
        cfg = config.load_models_config(project)
        doc.add("config", PASS, "模型档位配置：%s" % config.config_path())
    except RHError as exc:
        doc.add("config", FAIL, str(exc))
        cfg = None
    check_path(doc)
    if cfg:
        check_cli(doc, cfg)
        check_tiers(doc, cfg)
    check_skill_links(doc, project)
    check_project(doc, project)
    check_dashboard(doc, project)
    if net:
        check_net(doc)
    if live and cfg:
        check_live(doc, cfg, timeout)
    elif not live:
        doc.add("live", INFO, "未做真实握手：rh doctor --live（每个档位一次只读调用）")
    if project:
        try:
            (project / ".research").mkdir(exist_ok=True)
            (project / ".research" / "doctor.json").write_text(json.dumps(
                {"at": now_iso(), "items": doc.items}, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
    return doc


def render(doc: Doctor) -> str:
    L, cur = [], None
    for i in doc.items:
        if i["section"] != cur:
            cur = i["section"]
            L.append("\n[%s]" % cur)
        L.append("  %s %s" % (SYM[i["level"]], i["msg"]))
    n = {k: sum(1 for i in doc.items if i["level"] == k) for k in (PASS, WARN, FAIL)}
    L.append("\n结果：%d 通过 · %d 警告 · %d 失败" % (n[PASS], n[WARN], n[FAIL]))
    return "\n".join(L).lstrip("\n")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh doctor", description="环境自检（默认离线、无副作用）")
    p.add_argument("--live", action="store_true", help="每个档位做一次真实只读握手（消耗少量额度）")
    p.add_argument("--net", action="store_true", help="探测文献 API 可达性")
    p.add_argument("--timeout", type=float, default=180.0, help="--live 每次握手超时（秒）")
    p.add_argument("--json", action="store_true")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    doc = run(live=args.live, net=args.net, timeout=args.timeout)
    if args.json:
        print(json.dumps({"items": doc.items, "failed": doc.failed}, ensure_ascii=False, indent=2))
    else:
        print(render(doc))
    return 1 if doc.failed else 0
