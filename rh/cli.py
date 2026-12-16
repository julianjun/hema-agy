"""`rh` — Research Harness command line (stdlib only)."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__, gates, ledger, records, status, workspace
from .util import RHError, as_list, find_project, now_iso, parse_kv, read_doc

# per-kind CLI flags for `new`: (flag, field, type)
RECORD_FLAGS = {
    "obs": [("--exps", "source_exps", "list"), ("--baselines", "baselines", "list"), ("--slice", "slice", "str"),
            ("--metric", "metric", "str"), ("--effect", "effect", "str"), ("--systematic", "systematic", "bool"),
            ("--confidence", "confidence", "str")],
    "hyp": [("--motivated-by", "motivated_by", "list"), ("--assumption", "assumption_challenged", "str"),
            ("--stat", "test_statistic", "str"), ("--support", "criteria_support", "str"),
            ("--refute", "criteria_refute", "str"), ("--statement", "statement", "str")],
    "idea": [("--pain", "pain", "list"), ("--grounded-by", "grounded_by", "list"), ("--assumption", "assumption", "str"),
             ("--mechanism", "mechanism", "str"), ("--abstraction", "abstraction", "str"),
             ("--why-naive-fails", "why_naive_fails", "str"), ("--insight", "transferable_insight", "str"),
             ("--nearest", "nearest_work", "list"), ("--lit", "lit_logs", "list")],
    "decision": [("--question", "question", "str"), ("--option", "options", "append"),
                 ("--recommend", "recommendation", "str"), ("--related", "related", "list")],
    "task": [("--owner", "owner", "str"), ("--write-scope", "write_scope", "list"), ("--accept", "acceptance", "append"),
             ("--related", "related", "list")],
}
CMD_KIND = {"obs": "obs", "hyp": "hyp", "idea": "idea", "decide": "decision", "task": "task"}


def _emit(data: Any, as_json: bool, text: Optional[str] = None) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
    elif text is not None:
        print(text)


def _project(args: argparse.Namespace) -> Path:
    return find_project(Path(args.project) if getattr(args, "project", None) else None)


# ─── record commands ───────────────────────────────────────────────────────

def add_record_parsers(sub: argparse._SubParsersAction) -> None:
    for cmd, kind in CMD_KIND.items():
        p = sub.add_parser(cmd, help="%s 记录（%s）" % (records.KINDS[kind]["label"], kind))
        s = p.add_subparsers(dest="action", required=True)
        n = s.add_parser("new")
        n.add_argument("--title", required=True)
        for flag, field, typ in RECORD_FLAGS[kind]:
            if typ == "bool":
                n.add_argument(flag, dest=field, action="store_true")
            elif typ == "append":
                n.add_argument(flag, dest=field, action="append")
            else:
                n.add_argument(flag, dest=field)
        if kind == "decision":
            n.add_argument("--no-blocking", dest="no_blocking", action="store_true")
        n.add_argument("--json", action="store_true")
        ls = s.add_parser("list")
        ls.add_argument("--status")
        ls.add_argument("--json", action="store_true")
        sh = s.add_parser("show")
        sh.add_argument("id")
        st = s.add_parser("set")
        st.add_argument("id")
        st.add_argument("--status")
        st.add_argument("--verdict")
        st.add_argument("--next")
        st.add_argument("--field", action="append", help="key=value (scalar)")
        st.add_argument("--add", action="append", help="key=value (append to a list field)")
        st.add_argument("--log")
        lg = s.add_parser("log")
        lg.add_argument("id")
        lg.add_argument("text")
        if kind == "task":
            ap = s.add_parser("approve", help="人类批准任务（终端执行）")
            ap.add_argument("id")
            ap.add_argument("--note")
        if kind == "decision":
            rs = s.add_parser("resolve", help="人类拍板（终端执行）")
            rs.add_argument("id")
            rs.add_argument("--option", required=True)
            rs.add_argument("--note")
            wd = s.add_parser("withdraw")
            wd.add_argument("id")
            wd.add_argument("--note")


def handle_record(args: argparse.Namespace) -> int:
    project = _project(args)
    kind = CMD_KIND[args.cmd]
    a = args.action
    if a == "new":
        fields: Dict[str, Any] = {}
        for flag, field, typ in RECORD_FLAGS[kind]:
            v = getattr(args, field, None)
            if v in (None, False, []):
                continue
            fields[field] = as_list(v) if typ == "list" else v
        if kind == "hyp" and "statement" not in fields:
            fields["statement"] = args.title
        if kind == "decision":
            fields["blocking"] = not args.no_blocking
            fields.setdefault("question", args.title)
        rid, path = records.create(project, kind, args.title, fields)
        _emit({"id": rid, "path": str(path)}, args.json, "%s 已创建：%s" % (rid, path))
        return 0
    if a == "list":
        rows = records.list_records(project, kind, args.status)
        if args.json:
            _emit(rows, True)
        else:
            for r in rows:
                extra = r.get("verdict") if kind == "idea" else (r.get("owner") if kind == "task" else "")
                print("%-8s %-12s %-10s %s" % (r["id"], r.get("status"), extra or "", r.get("title")))
        return 0
    if a == "show":
        _, _, p = records.load(project, args.id)
        print(p.read_text(encoding="utf-8"))
        return 0
    if a == "log":
        records.update(project, args.id, log=args.text)
        print("已记录到 %s" % args.id)
        return 0
    if a == "set":
        fields = parse_kv(args.field)
        if args.status:
            fields["status"] = args.status
        if args.verdict:
            fields["verdict"] = args.verdict
        if args.next:
            fields["next"] = args.next
        if fields.get("status") == "approved" and kind == "task":
            raise RHError("任务批准请用 `rh task approve %s`（需人类在终端执行）" % args.id)
        if kind == "decision" and fields.get("status") == "decided":
            raise RHError("决策请用 `rh decide resolve %s --option …`（需人类在终端执行）" % args.id)
        add: Dict[str, List[Any]] = {}
        for item in args.add or []:
            k, _, v = item.partition("=")
            add.setdefault(k.strip(), []).append(v.strip())
        records.update(project, args.id, fields=fields, add=add, log=args.log)
        print("%s 已更新" % args.id)
        return 0
    if a == "approve":
        records.require_human("批准任务")
        meta, _, _ = records.load(project, args.id)
        if not as_list(meta.get("write_scope")):
            print("提示：该任务没有 write_scope；Agent 仍不能获得写权限。", file=sys.stderr)
        records.approve_task(project, args.id, args.note)
        print("%s 已批准" % args.id)
        return 0
    if a == "resolve":
        records.require_human("决策拍板")
        records.resolve_decision(project, args.id, args.option, args.note)
        print("%s 已拍板：%s" % (args.id, args.option))
        return 0
    if a == "withdraw":
        records.update(project, args.id, fields={"status": "withdrawn"}, log="撤回" + ("：" + args.note if args.note else ""))
        print("%s 已撤回" % args.id)
        return 0
    raise RHError("unknown action %s" % a)


# ─── referee ───────────────────────────────────────────────────────────────

def handle_referee(args: argparse.Namespace) -> int:
    """Turn an unresolved Carbon/Neon×Astra disagreement into a falsifiable probe."""
    project = _project(args)
    related = as_list(args.related)
    owner = getattr(args, "owner", None) or "codex_coder"
    stmt = "裁判：%s" % args.question
    hid, _ = records.create(project, "hyp", stmt, {
        "statement": args.question, "motivated_by": related,
        "criteria_support": args.support or "（主张 A 成立的判据，实验前写死）",
        "criteria_refute": args.refute or "（主张 B 成立的判据，实验前写死）",
        "test_statistic": args.stat or "",
    })
    records.update(project, hid, log="分歧双方：\n- 主张 A：%s\n- 主张 B：%s" % (args.claim_a, args.claim_b))
    tid, _ = records.create(project, "task", "裁判探针：%s" % args.question, {
        "owner": owner, "related": [hid] + related, "write_scope": as_list(args.write_scope) or ["scripts/", "scratch/"],
        "acceptance": ["按 %s 的判据给出 supports/refutes，实验经 rh exp 登记并关联 %s" % (hid, hid)],
    })
    print("已生成裁判假设 %s 与执行任务 %s（owner=%s；需人类 `rh task approve %s` 后才能写代码）" % (hid, tid, owner, tid))
    return 0


# ─── experiments ───────────────────────────────────────────────────────────

def add_exp_parser(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("exp", help="实验账本")
    s = p.add_subparsers(dest="action", required=True)
    for name in ("new", "start"):
        n = s.add_parser(name)
        n.add_argument("--title", required=True)
        n.add_argument("--kind", required=True, choices=ledger.KINDS)
        n.add_argument("--purpose", required=True)
        n.add_argument("--hypothesis")
        n.add_argument("--baseline")
        n.add_argument("--compare-to")
        n.add_argument("--config", action="append", default=[])
        n.add_argument("--param", action="append", default=[])
        n.add_argument("--dataset", help="name@version")
        n.add_argument("--tag", action="append", default=[])
        n.add_argument("--cwd")
        n.add_argument("--metrics-file", help="命令结束后自动读取的指标 JSON（相对 --cwd）；默认读 $RH_EXP_DIR/metrics.json")
        if name == "start":
            n.add_argument("--detach", action="store_true")
        n.add_argument("--json", action="store_true")
        n.add_argument("command", nargs=argparse.REMAINDER)
    r = s.add_parser("run")
    r.add_argument("id")
    r.add_argument("--detach", action="store_true")
    s.add_parser("refresh").add_argument("id", nargs="?")
    m = s.add_parser("metrics")
    m.add_argument("id")
    m.add_argument("--file")
    m.add_argument("--set", action="append", default=[])
    m.add_argument("--slice", action="append", default=[], help="name:metric=value")
    m.add_argument("--figure", action="append", default=[])
    m.add_argument("--badcase", action="append", default=[])
    m.add_argument("--checkpoint", action="append", default=[])
    c = s.add_parser("close")
    c.add_argument("id")
    c.add_argument("--verdict", required=True, choices=ledger.VERDICTS)
    c.add_argument("--conclusion", required=True)
    c.add_argument("--next")
    s.add_parser("cancel").add_argument("id")
    ls = s.add_parser("list")
    ls.add_argument("--status")
    ls.add_argument("--kind")
    ls.add_argument("--json", action="store_true")
    sh = s.add_parser("show")
    sh.add_argument("id")
    sh.add_argument("--json", action="store_true")
    cp = s.add_parser("compare")
    cp.add_argument("a")
    cp.add_argument("b")
    cp.add_argument("--json", action="store_true")
    im = s.add_parser("import")
    im.add_argument("path")
    im.add_argument("--title")
    im.add_argument("--note")


def handle_exp(args: argparse.Namespace) -> int:
    project = _project(args)
    a = args.action
    if a in ("new", "start"):
        cmd = list(args.command or [])
        if cmd and cmd[0] == "--":
            cmd = cmd[1:]
        # several argv tokens → keep each token intact (shell-quote them); one token → a shell string
        command = shlex.join(cmd) if len(cmd) > 1 else (cmd[0] if cmd else None)
        meta = ledger.new(project, args.title, args.kind, args.purpose, command or None, args.hypothesis,
                          args.baseline, args.compare_to, args.config, parse_kv(args.param), args.dataset,
                          args.tag, args.cwd, args.metrics_file)
        if a == "start":
            meta = ledger.run(project, meta["id"], detach=args.detach)
        _emit(meta, args.json, "%s %s（%s）" % (meta["id"], meta["status"], meta["_dir"]))
        return 0 if meta["status"] in ("planned", "running", "succeeded") else 1
    if a == "run":
        meta = ledger.run(project, args.id, detach=args.detach)
        print("%s %s%s" % (meta["id"], meta["status"], ("\n" + meta["error_summary"]) if meta.get("error_summary") else ""))
        return 0 if meta["status"] in ("running", "succeeded") else 1
    if a == "refresh":
        metas = [ledger.refresh_one(project, args.id)] if args.id else ledger.refresh_all(project)
        for m in metas:
            print("%s %s" % (m["id"], m["status"]))
        return 0
    if a == "metrics":
        meta = ledger.set_metrics(project, args.id, args.file, parse_kv(args.set), args.slice, args.figure,
                                  args.badcase, args.checkpoint)
        print(json.dumps(meta.get("metrics"), ensure_ascii=False, indent=2))
        return 0
    if a == "close":
        meta = ledger.close(project, args.id, args.verdict, args.conclusion, args.next)
        print("%s 已复盘：%s" % (meta["id"], args.verdict))
        return 0
    if a == "cancel":
        print("%s %s" % (args.id, ledger.cancel(project, args.id)["status"]))
        return 0
    if a == "list":
        rows = ledger.list_exps(project, args.status, args.kind)
        if args.json:
            _emit(rows, True)
        else:
            for m in rows:
                ov = (m.get("metrics") or {}).get("overall") or {}
                mt = ", ".join("%s=%s" % (k, ("%.4g" % v) if isinstance(v, float) else v) for k, v in list(ov.items())[:3])
                print("%-8s %-10s %-9s %-34s %s %s" % (m["id"], m.get("status"), m.get("kind"), (m.get("title") or "")[:34],
                                                    mt, "" if m.get("conclusion") or m.get("status") in ("planned", "running") else "⚠️未复盘"))
        return 0
    if a == "show":
        meta = ledger.load_meta(project, args.id)
        if args.json:
            _emit(meta, True)
        else:
            print((project / meta["_dir"] / "summary.md").read_text(encoding="utf-8"))
        return 0
    if a == "compare":
        diff = ledger.compare(project, args.a, args.b)
        if args.json:
            _emit(diff, True)
            return 0
        print("## 运行上下文差异（%s vs %s）" % (diff["a"], diff["b"]))
        for d in diff["context_diff"] or [{"key": "（无）", "a": "", "b": ""}]:
            print("  %-24s %s  →  %s" % (d["key"], d["a"], d["b"]))
        print("## 生效参数差异")
        for d in diff["param_diff"] or [{"key": "（无）", "a": "", "b": ""}]:
            print("  %-40s %s  →  %s" % (d["key"], d["a"], d["b"]))
        print("## 指标")
        for d in diff["metric_diff"]:
            print("  %-40s %s  →  %s%s" % (d["key"], d["a"], d["b"], ("  (Δ %+.4g)" % d["delta"]) if d["delta"] is not None else ""))
        return 0
    if a == "import":
        meta = ledger.import_legacy(project, args.path, args.title, args.note)
        print("%s 已导入（legacy，目的待补充）" % meta["id"])
        return 0
    raise RHError("unknown exp action")


# ─── main ──────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh", description="Research Harness：强 Baseline 复现 → 诊断 → 探针 → Idea → 方法学闭环")
    p.add_argument("--version", action="version", version="rh %s" % __version__)
    p.add_argument("--project", help="课题根目录（默认向上查找 .research/）")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("init", help="初始化/接管课题目录")
    i.add_argument("path", nargs="?", default=".")
    i.add_argument("--title")
    i.add_argument("--apply-plan", action="store_true", help="执行 research/ADOPTION_PLAN.md（人类）")
    i.add_argument("--undo-adoption", action="store_true")
    i.add_argument("--rescan", action="store_true")
    i.add_argument("--json", action="store_true")

    st = sub.add_parser("status", help="当前阶段、阻塞决策、下一步")
    st.add_argument("--json", action="store_true")
    sub.add_parser("check", help="目录卫生与记录一致性检查").add_argument("--json", action="store_true")
    g = sub.add_parser("gate", help="门禁：charter | baseline NAME | idea ID | method | ledger")
    g.add_argument("name")
    g.add_argument("arg", nargs="?")
    g.add_argument("--json", action="store_true")
    t = sub.add_parser("trail", help="打印证据链")
    t.add_argument("id")
    t.add_argument("--json", action="store_true")

    add_record_parsers(sub)
    rf = sub.add_parser("referee", help="把未决分歧变成可证伪探针")
    rf.add_argument("--question", required=True)
    rf.add_argument("--claim-a", required=True, help="甲方（如 Carbon/Neon）的主张")
    rf.add_argument("--claim-b", required=True, help="乙方（如 Astra）的主张")
    rf.add_argument("--support")
    rf.add_argument("--refute")
    rf.add_argument("--stat")
    rf.add_argument("--related")
    rf.add_argument("--write-scope")
    rf.add_argument("--owner", default="codex_coder", help="执行探针的档位（codex_coder 或 agy_coder）")
    add_exp_parser(sub)

    c = sub.add_parser("call", help="跨端调用（agy|codex），记录 handoff", add_help=False)
    c.add_argument("rest", nargs=argparse.REMAINDER)

    for name, hlp in (("lit", "文献检索/核验"), ("cards", "方法卡片库"), ("drpack", "Deep Research 任务包"),
                      ("web", "网页版 GPT 调研任务包（人类当信使）"), ("atlas", "顶会荣誉论文资产库"),
                      ("note", "人类笔记（持久、Agent 会读）"), ("direction", "研究方向演化"),
                      ("timeline", "研究时间线（想了什么→做了什么→学到什么）"),
                      ("dash", "Web 看板"), ("doctor", "环境自检")):
        q = sub.add_parser(name, help=hlp, add_help=False)
        q.add_argument("rest", nargs=argparse.REMAINDER)
    return p


PASSTHROUGH = ("call", "lit", "cards", "drpack", "web", "atlas", "note", "direction", "timeline", "dash", "doctor")


def _passthrough(cmd: str, rest: List[str]) -> int:
    if cmd == "call":
        from . import bridges

        return bridges.main(rest)
    if cmd == "lit":
        from .lit import cli as lit_cli

        return lit_cli.main(rest)
    if cmd == "cards":
        from . import cards

        return cards.main(rest)
    if cmd == "drpack":
        from . import drpack

        return drpack.main(rest)
    if cmd == "web":
        from . import webresearch

        return webresearch.main(rest)
    if cmd == "atlas":
        from .atlas import cli as atlas_cli

        return atlas_cli.main(rest)
    if cmd in ("note", "direction"):
        from . import notes

        return notes.main(rest, direction_mode=(cmd == "direction"))
    if cmd == "timeline":
        from . import timeline

        return timeline.main(rest)
    if cmd == "dash":
        from .dashboard import server

        return server.main(rest)
    from . import doctor

    return doctor.main(rest)


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # global --project must precede the subcommand; passthrough commands own their own parsers
    if len(argv) >= 2 and argv[0] == "--project":
        os.environ["RH_PROJECT"] = str(Path(argv[1]).resolve())
        argv = argv[2:]
    parser = build_parser()
    try:
        if argv and argv[0] in PASSTHROUGH:
            return _passthrough(argv[0], argv[1:])
        args = parser.parse_args(argv)
        if args.project:
            os.environ["RH_PROJECT"] = str(Path(args.project).resolve())
        cmd = args.cmd
        if cmd == "init":
            target = Path(os.environ.get("RH_PROJECT") or args.path).resolve()
            if args.apply_plan:
                _emit(workspace.apply_plan(target), True)
            elif args.undo_adoption:
                _emit(workspace.undo_adoption(target), True)
            elif args.rescan:
                plan = workspace.scan(target)
                print("已重新扫描：research/ADOPTION_PLAN.md（%d 项）" % len(plan["ops"]))
            else:
                rep = workspace.init(target, args.title)
                if args.json:
                    _emit(rep, True)
                else:
                    print("课题已就绪：%s" % rep["project"])
                    for k, v in rep["blocks"].items():
                        print("  %-11s %s" % (k, v))
                    if rep["created"]:
                        print("  新建：" + ", ".join(rep["created"]))
                    if rep.get("adoption_needed"):
                        print("\n检测到已有内容 → 已生成接管计划 %s（%s）" % (rep["adoption_plan"], rep["adoption_summary"]))
                        print("请人类审阅后执行：rh init --apply-plan（可 rh init --undo-adoption 撤销）")
                    print("\n下一步：补全 research/project.md，然后 rh gate charter")
            return 0
        if cmd == "status":
            st = status.compute(_project(args))
            _emit(st, args.json, None if args.json else status.render(st))
            return 0
        if cmd == "check":
            issues = workspace.check(_project(args))
            if args.json:
                _emit(issues, True)
            else:
                for it in issues:
                    print("%s %s" % ({"error": "❌", "info": "ℹ️ "}.get(it["level"], "⚠️ "), it["msg"]))
                n = len([i for i in issues if i["level"] != "info"])
                print("检查完成：%d 个问题" % n if n else "✅ 目录与记录一致")
            return 1 if any(i["level"] == "error" for i in issues) else 0
        if cmd == "gate":
            rep = gates.run_gate(_project(args), args.name, args.arg)
            _emit(rep.as_dict(), args.json, None if args.json else gates.render(rep))
            return 0 if rep.passed else 1
        if cmd == "trail":
            tr = status.trail(_project(args), args.id)
            _emit(tr, args.json, None if args.json else status.render_trail(tr))
            return 0
        if cmd in CMD_KIND:
            return handle_record(args)
        if cmd == "referee":
            return handle_referee(args)
        if cmd == "exp":
            return handle_exp(args)
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0
