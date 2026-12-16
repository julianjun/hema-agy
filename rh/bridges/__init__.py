"""Unified cross-CLI call: tier resolution → access policy → handoff → run → verify.

Usable as `rh call agy|codex ...`, `scripts/bridges/call_agy.py ...`,
`scripts/bridges/call_codex.py ...` or from the MCP wrapper.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import config, records
from ..util import RH_HOME, RHError, as_list, atomic_write, find_project, now_iso, read_doc, read_json, rel, write_json
from . import agy as agy_t
from . import codex as codex_t
from .common import (EXIT_ERROR, EXIT_OK, EXIT_SCOPE, EXIT_TIMEOUT, EXIT_UNAVAILABLE, EXIT_USAGE,
                     READONLY_PURPOSES, changed_files, context_manifest, extract_json_block, new_handoff_dir,
                     run_process, scope_violations, snapshot, write_handoff_files)

ROLES = Path(__file__).resolve().parent.parent / "prompts" / "roles"


def _augmented_path(cur_path: str) -> str:
    home = Path.home()
    extras = [str(home / ".local" / "bin"), str(home / ".local" / "node" / "bin")]
    parts = [p for p in (cur_path or "").split(os.pathsep) if p]
    for e in reversed(extras):
        if e not in parts and os.path.isdir(e):
            parts.insert(0, e)
    return os.pathsep.join(parts)


def decide_access(tier: Dict[str, Any], want_write: bool, purpose: str, task_meta: Optional[Dict[str, Any]],
                  task_id: Optional[str], journaled_scope: Optional[List[str]] = None) -> Dict[str, Any]:
    """Read-Only First policy. Returns {"access":..., "write_scope": [...]} or raises RHError."""
    if not want_write:
        return {"access": "read-only", "write_scope": [], "reason": "default read-only"}
    if tier["write_forbidden"]:
        raise RHError("%s 是只读审稿档位，永远不能写（Read-Only First）" % tier["tier"])
    if purpose in READONLY_PURPOSES:
        raise RHError("purpose=%s 属于排查/审计类，必须先只读产出《配置与假设差异清单》；确认后以 purpose=implement 再申请写权限" % purpose)
    if not task_id or not task_meta:
        raise RHError("写权限必须通过 --task T00x 指定一个已批准的任务（含 write_scope）")
    if not task_meta.get("approved_by") or task_meta.get("status") not in ("approved", "in_progress", "review"):
        raise RHError("任务 %s 尚未被人类批准（当前 status=%s）。请人类执行：rh task approve %s" % (task_id, task_meta.get("status"), task_id))
    scope = [str(s) for s in as_list(task_meta.get("write_scope")) if str(s).strip()]
    if not scope:
        raise RHError("任务 %s 没有声明 write_scope（允许修改的路径）" % task_id)
    if journaled_scope is None:
        raise RHError("任务 %s 没有人类批准记录（.research/approvals.jsonl）。请人类执行：rh task approve %s" % (task_id, task_id))
    extra = [x for x in scope if x not in journaled_scope]
    if extra:
        raise RHError("任务 %s 的 write_scope 在批准后被扩大（新增：%s），需要人类重新批准：rh task approve %s"
                      % (task_id, ", ".join(extra), task_id))
    return {"access": "workspace-write", "write_scope": scope, "reason": "approved task %s" % task_id}


def compose_request(project: Path, tier: Dict[str, Any], prompt: str, purpose: str, access: Dict[str, Any],
                    manifest: Dict[str, Any], task_id: Optional[str], task_body: Optional[str],
                    caller: str, inline: bool) -> str:
    role_file = ROLES / ("%s.md" % tier["tier"])
    role = role_file.read_text(encoding="utf-8") if role_file.is_file() else ""
    L = ["# Handoff 请求", "",
         "> 调用方：%s → 被调用：%s（%s）｜目的：%s｜权限：%s" % (caller, tier["tier"], tier["persona"], purpose, access["access"]),
         "", role.strip(), "",
         "## 课题上下文",
         "- 课题根目录：`%s`；协作硬约束见 `AGENTS.md`，全局共识见 `research/shared.md`（请先读）。" % project]
    if (project / "research" / "DIRECTION.md").is_file():
        L.append("- 当前研究方向与演化理由：`research/DIRECTION.md`。")
    if (project / "research" / "notes" / "HUMAN_NOTES.md").is_file():
        L.append("- 人类笔记：`research/notes/HUMAN_NOTES.md`（置顶与待办优先于你的推断；与之冲突时明确指出）。")
    if task_id:
        L.append("- 关联任务：`%s`（Spec 见下文）" % task_id)
    if manifest["files"]:
        L += ["", "## 相关文件（请自行读取，不要假设其内容）"]
        for f in manifest["files"]:
            L.append("- `%s`%s" % (f["path"], ("  sha256:%s" % f["sha256"][:12]) if f.get("sha256") else ""))
        if inline:
            budget = 200 * 1024
            for f in manifest["files"]:
                p = project / f["path"]
                if f["type"] != "file" or not f.get("size") or f["size"] > budget:
                    continue
                try:
                    txt = p.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                budget -= f["size"]
                L += ["", "### %s" % f["path"], "```", txt, "```"]
    if task_body:
        L += ["", "## 任务 Spec（%s）" % task_id, task_body.strip()]
    L += ["", "## 本次请求", prompt.strip(), "", "## 输出要求",
          "- 用中文回答；区分【事实】（可在文件/实验/论文中核对）与【推断】。",
          "- 不编造实验结果、数字或引用；不确定就写“不确定”。",
          "- 如需结构化结论，请在回答最后附一个 ```json 代码块。"]
    if access["access"] == "read-only":
        L.append("- **只读**：不得修改、创建或删除任何文件；不得运行有副作用的命令。")
    else:
        L.append("- 允许修改的范围（write_scope）：%s；此外只允许写 experiments/、scratch/ 与任务文件。越界修改会被自动检测并报告。"
                 % ", ".join("`%s`" % s for s in access["write_scope"]))
        L.append("- 结束时列出：改了哪些文件、为什么、如何验证。")
    return "\n".join(L) + "\n"


def call(cli: str, tier_name: str, prompt: str, project: Optional[Path] = None, purpose: str = "consult",
         files: Optional[List[str]] = None, task_id: Optional[str] = None, want_write: bool = False,
         resume: Optional[str] = None, model: Optional[str] = None, effort: Optional[str] = None,
         timeout: Optional[float] = None, inline: bool = False, add_dirs: Optional[List[str]] = None,
         caller: Optional[str] = None) -> Dict[str, Any]:
    project = Path(project or find_project()).resolve()
    cfg = config.load_models_config(project)
    tier = config.tier_settings(cfg, tier_name, model, effort)
    if tier["cli"] != cli:
        raise RHError("tier %s belongs to %s, not %s" % (tier_name, tier["cli"], cli))
    caller = caller or os.environ.get("RH_AGENT", "human")
    task_meta, task_body, task_rel = None, None, None
    if task_id:
        tm, tb, tp = records.load(project, task_id)
        task_meta, task_body, task_rel = tm, tb, rel(tp, project)
        if records.restricted_file(project, tp):
            task_body, task_rel = "仅查 rh task tree %s 的活动证据。旧日志与交付已收起。" % task_id, None
    access = decide_access(tier, want_write, purpose, task_meta, task_id,
                           records.approved_scope(project, task_id) if task_id else None)
    resume_thread = None
    if resume:
        prev = read_json(project / ".research" / "handoffs" / resume / "meta.json")
        if not prev or not prev.get("thread_id"):
            raise RHError("cannot resume %s: no thread id recorded" % resume)
        if prev.get("tier") != tier_name:
            raise RHError("cannot resume %s with a different tier (%s ≠ %s)" % (resume, prev.get("tier"), tier_name))
        resume_thread = prev["thread_id"]
    file_list = list(files or [])
    for filename in file_list:
        target = (project / filename).resolve()
        if project in target.parents and (records.restricted_file(project, target)
                                           or project / ".research/recycle" in target.parents):
            raise RHError("交接只使用活动记录")
    if task_rel and task_rel not in file_list:
        file_list.append(task_rel)
    manifest = context_manifest(project, file_list, task_id, purpose, caller, tier_name)
    d = new_handoff_dir(project, tier_name)
    request = compose_request(project, tier, prompt, purpose, access, manifest, task_id, task_body, caller, inline)
    write_handoff_files(d, request, manifest)
    meta: Dict[str, Any] = {
        "id": d.name, "tier": tier_name, "cli": cli, "persona": tier["persona"], "model": tier["model"],
        "model_resolved_by": tier["model_resolved_by"], "effort": tier["effort"], "access": access["access"],
        "write_scope": access["write_scope"], "purpose": purpose, "task": task_id, "caller": caller,
        "resume_of": resume, "started": now_iso(), "status": "running",
    }
    write_json(d / "meta.json", meta)
    env = dict(os.environ)
    env["PATH"] = _augmented_path(env.get("PATH", ""))
    env["RH_AGENT"] = tier_name
    env["RH_PROJECT"] = str(project)
    env["RH_HANDOFF"] = d.name
    t_out = float(timeout or tier["timeout_sec"])
    before = snapshot(project)  # also verifies that read-only calls really changed nothing
    if cli == "codex":
        meta["cli_version"] = codex_t.version(tier["bin"])
        minv = tier["cli_cfg"].get("min_version")
        if meta["cli_version"] and minv and codex_t.version_tuple(meta["cli_version"]) < codex_t.version_tuple(str(minv)):
            meta["warning"] = "codex-cli %s < %s；请升级（本项目只使用 codex exec）" % (meta["cli_version"], minv)
        last = d / "last_message.txt"
        argv = codex_t.build(tier, access["access"], project, last, resume_thread,
                             (add_dirs or []) if access["access"] == "workspace-write" else [])
        meta["argv"] = argv[:-1] + ["<prompt:stdin>"]
        rr = run_process(argv, project, request, t_out, env, d / "raw_events.jsonl")
        parsed = codex_t.parse(rr.stdout_lines, rr.returncode, rr.stderr, last)
        auth_pat, model_pat = codex_t.AUTH_PAT, codex_t.MODEL_PAT
    else:
        argv, stdin_text, transport = agy_t.build(tier, request, access["access"], d / "request.md",
                                                  add_dirs or [], resume_thread)
        meta["transport"] = transport
        meta["argv"] = [a if len(a) < 300 else "<prompt>" for a in argv]
        rr = run_process(argv, project, stdin_text, t_out, env, d / "raw_events.jsonl")
        parsed = agy_t.parse(transport, rr.stdout_lines, rr.returncode, rr.stderr)
        err_txt = (parsed.get("error") or "") + "\n" + (rr.stderr or "")
        # Retry once on transient 0-turn SSH proxy tunnel EOFs
        if not rr.not_found and not rr.timed_out and parsed.get("error") and agy_t.TRANSIENT_PAT.search(err_txt):
            time.sleep(1.5)
            rr = run_process(argv, project, stdin_text, t_out, env, d / "raw_events.jsonl")
            parsed = agy_t.parse(transport, rr.stdout_lines, rr.returncode, rr.stderr)
            err_txt = (parsed.get("error") or "") + "\n" + (rr.stderr or "")
        # Graceful region fallback (e.g. Hydrogen blocked by current proxy region → Neon)
        if (not rr.not_found and not rr.timed_out and parsed.get("error")
                and agy_t.REGION_PAT.search(err_txt) and tier.get("fallback_model")):
            orig_model = tier["model"]
            tier_fb = dict(tier, model=tier["fallback_model"],
                           effort=tier.get("fallback_effort") or tier["effort"])
            argv, stdin_text, transport = agy_t.build(tier_fb, request, access["access"], d / "request.md",
                                                      add_dirs or [], resume_thread)
            meta["fallback_from"] = orig_model
            meta["model"] = tier_fb["model"]
            meta["effort"] = tier_fb["effort"]
            meta["argv"] = [a if len(a) < 300 else "<prompt>" for a in argv]
            meta["warning"] = "首选模型 %s 当前代理出口地区不支持，已自动回退至 %s" % (orig_model, tier_fb["model"])
            rr = run_process(argv, project, stdin_text, t_out, env, d / "raw_events.jsonl")
            parsed = agy_t.parse(transport, rr.stdout_lines, rr.returncode, rr.stderr)
        auth_pat, model_pat = agy_t.AUTH_PAT, agy_t.MODEL_PAT
    meta["ended"] = now_iso()
    meta["duration_sec"] = rr.duration
    meta["exit_code"] = rr.returncode
    meta["thread_id"] = parsed.get("thread_id")
    meta["model_reported"] = parsed.get("model_reported")
    code = EXIT_OK
    if rr.not_found:
        meta["status"], meta["error"] = "unavailable", "%s 未安装或不在 PATH（%s）" % (cli, tier["bin"])
        code = EXIT_UNAVAILABLE
    elif rr.timed_out:
        meta["status"], meta["error"] = "timeout", "超时 %.0fs，已终止整个进程组；未自动重试" % t_out
        code = EXIT_TIMEOUT
    elif parsed.get("error"):
        err = parsed["error"]
        if auth_pat.search(err) or auth_pat.search(rr.stderr or ""):
            meta["status"], code = "unavailable", EXIT_UNAVAILABLE
            err += "\n提示：请先在终端交互式登录 `%s`。" % cli
        elif model_pat.search(err) or model_pat.search(rr.stderr or ""):
            meta["status"], code = "error", EXIT_ERROR
            err += "\n提示：模型 %s 不可用，运行 `rh doctor` 并设置 RH_TIER_%s_MODEL。" % (meta["model"], tier_name.upper())
        else:
            meta["status"], code = "error", EXIT_ERROR
        meta["error"] = err
    else:
        meta["status"] = "ok"
    response = parsed.get("response") or ""
    atomic_write(d / "response.md", response if response else "（无回答）\n\n错误：%s\n" % meta.get("error"))
    js = extract_json_block(response)
    if js is not None:
        write_json(d / "response.json", js)
        meta["has_json"] = True
    if before is not None:
        changed = changed_files(project, before)
        changed = [c for c in changed if not c.startswith(".research/handoffs/")]
        meta["changed_files"] = changed
        if access["access"] == "read-only":
            viol = changed
        else:
            viol = scope_violations(changed, access["write_scope"], task_rel)
        meta["scope_violations"] = viol
        if viol:
            meta["status"] = "scope_violation" if meta["status"] == "ok" else meta["status"]
            code = EXIT_SCOPE if code == EXIT_OK else code
    write_json(d / "meta.json", meta)
    if task_id:
        try:
            records.update(project, task_id, log="handoff %s → %s [%s] %s" % (d.name, tier_name, meta["status"],
                                                                         ("越界改动：" + ", ".join(meta.get("scope_violations") or [])) if meta.get("scope_violations") else ""))
        except RHError:
            pass
    meta["handoff_dir"] = rel(d, project)
    meta["exit"] = code
    return meta


def build_parser(cli: Optional[str] = None) -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="call_%s" % (cli or "<cli>"),
                                description="Cross-CLI call with a recorded handoff (.research/handoffs/).")
    if cli is None:
        p.add_argument("cli", choices=["agy", "codex"])
    p.add_argument("--tier", required=True, choices=list(config.TIERS))
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--prompt")
    g.add_argument("--prompt-file")
    p.add_argument("--purpose", default="consult",
                   help="consult|plan|review|audit|debug|repro|implement|summarize ... (audit/debug/repro/review force read-only)")
    p.add_argument("--files", nargs="*", default=[], help="context files (paths relative to project)")
    p.add_argument("--inline", action="store_true", help="inline small context files into the request")
    p.add_argument("--task", help="task id (T00x); required for --write")
    p.add_argument("--write", action="store_true", help="request workspace-write (needs an approved task)")
    p.add_argument("--resume", help="handoff id to continue (same tier)")
    p.add_argument("--model")
    p.add_argument("--effort")
    p.add_argument("--timeout", type=float)
    p.add_argument("--add-dir", action="append", default=[])
    p.add_argument("--project")
    p.add_argument("--json", action="store_true", help="print the handoff meta as JSON")
    return p


def main(argv: Optional[List[str]] = None, cli: Optional[str] = None) -> int:
    args = build_parser(cli).parse_args(argv)
    the_cli = cli or args.cli
    try:
        prompt = args.prompt if args.prompt is not None else Path(args.prompt_file).read_text(encoding="utf-8")
        meta = call(the_cli, args.tier, prompt, project=Path(args.project) if args.project else None,
                    purpose=args.purpose, files=args.files, task_id=args.task, want_write=args.write,
                    resume=args.resume, model=args.model, effort=args.effort, timeout=args.timeout,
                    inline=args.inline, add_dirs=args.add_dir)
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return EXIT_USAGE
    if args.json:
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    else:
        print("[handoff %s] %s → %s (%s, %s) status=%s" % (meta["id"], meta["caller"], meta["tier"], meta["model"],
                                                         meta["access"], meta["status"]))
        if meta.get("warning"):
            print("note: %s" % meta["warning"], file=sys.stderr)
        if meta.get("error"):
            print("error: %s" % meta["error"], file=sys.stderr)
        if meta.get("scope_violations"):
            print("⚠️ 越界/只读期间的改动：%s" % ", ".join(meta["scope_violations"]), file=sys.stderr)
        resp = (Path(find_project(Path(args.project) if args.project else None)) / meta["handoff_dir"] / "response.md")
        if meta["status"] in ("ok", "scope_violation"):
            print(resp.read_text(encoding="utf-8"))
        print("\n(完整记录：%s/)" % meta["handoff_dir"])
    return meta["exit"]
