"""`rh` — Research Harness command line (stdlib only)."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__, gates, ledger, records, status, workspace, collection
from .util import RHError, as_list, find_project, now_iso, parse_kv, read_doc

# per-kind CLI flags for `new`: (flag, field, type)
RECORD_FLAGS = {
    "why": [("--from", "sources", "list"), ("--parent", "parent", "str"), ("--route", "route", "str"),
            ("--expected", "expected", "str"), ("--observed", "observed", "str"),
            ("--explain", "explanation", "str"), ("--rival", "rival", "str"), ("--test", "test", "str"),
            ("--cost", "cost", "str")],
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
CMD_KIND = {"why": "why", "obs": "obs", "hyp": "hyp", "idea": "idea", "decide": "decision", "task": "task"}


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
        if kind in records.THOUGHT_KINDS:
            n.add_argument("--proposed-by", choices=("human", "ai"), help="实际提出者，AI 代记人类建议时选 human")
        for flag, field, typ in RECORD_FLAGS[kind]:
            if typ == "bool":
                n.add_argument(flag, dest=field, action="store_true")
            elif typ == "append":
                n.add_argument(flag, dest=field, action="append")
            else:
                n.add_argument(flag, dest=field)
        if kind == "why":
            tree = s.add_parser("tree", help="追问、竞争解释、实验与后续分支")
            tree.add_argument("--json", action="store_true")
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
            tree = s.add_parser("tree", help="从原话查看各轮方案、分支与活动实验")
            tree.add_argument("id", nargs="?")
            tree.add_argument("--json", action="store_true")
            tree.add_argument("--overview", action="store_true", help="先看全局覆盖、未完成项与未选项，不展示最近结论")
            sy = s.add_parser("story", help="研究脉络：每一轮你说了什么、为什么这样设计、做了什么、结果和你的笔记")
            sy.add_argument("id", help="研究主线编号")
            sy.add_argument("--json", action="store_true")
            sy.add_argument("--compact", action="store_true", help="省略步骤和术语，便于交给另一个模型")
            frame = s.add_parser("frame", help="给研究主线记录目标、边界与值得辨别的角度，不排实验")
            frame.add_argument("id")
            frame.add_argument("--file", required=True)
            mp = s.add_parser("map", help="为既有委托补录问题分支或实验关联，不改任务与审批")
            mp.add_argument("id")
            mp.add_argument("--file", required=True)
            dp = s.add_parser("dispatch", help="代记聊天中的探索委托，已有相同派活时沿用原任务")
            dp.add_argument("--prompt", required=True, help="研究员的原话")
            dp.add_argument("--title")
            dp.add_argument("--budget", default="")
            dp.add_argument("--related", help="关联记录，逗号分隔")
            dp.add_argument("--owner", default="auto")
            dp.add_argument("--mainline", action="store_true", help="只开研究主线，不安排具体实验")
            dp.add_argument("--root", help="在这条主线下新开一轮设计")
            dp.add_argument("--json", action="store_true")
            fb = s.add_parser("feedback", help="代记研究员在聊天里对原方案的修改意见，重新待审")
            fb.add_argument("id")
            fb.add_argument("text")
            ap = s.add_parser("approve", help="人类批准任务（终端执行）")
            ap.add_argument("id")
            ap.add_argument("--note")
            ap.add_argument("--only", action="append", help="只批准勾选的实验标题，可重复")
            pl = s.add_parser("plan", help="提交给人类在看板审阅的人话执行方案（含关键防误解设定）")
            pl.add_argument("id")
            pl.add_argument("--summary", required=True, help="一两句大白话说清准备怎么做")
            pl.add_argument("--design", default="", help="对比对象、数据集与评价指标（人话）")
            pl.add_argument("--guardrail", action="append", default=[], help="AI 替人类把关的关键防误解设定（可重复，1-4条）")
            pl.add_argument("--cost", default="", help="预计 GPU 与耗时")
            pl.add_argument("--evidence", help="派活方案必填，项目内取证 JSON，格式见 research-copilot/references/dispatch.md")
            pl.add_argument("--write-scope", help="允许修改路径（逗号分隔）")
            pl.add_argument("--accept", action="append", help="验收标准（可重复）")
            pl.add_argument("--json", action="store_true")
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
    if kind == "task" and a == "story":
        from . import story
        data = story.line(project, args.id)
        _emit(data, args.json, None if args.json else story.render(data, compact=args.compact))
        return 0
    if kind == "task" and a in ("tree", "map", "frame"):
        from . import outline
        if a == "frame":
            outline.frame(project, args.id, args.file)
            print("%s 主线已记录。尚未排实验。" % args.id)
        elif a == "map":
            count = outline.register(project, args.id, args.file)
            print("%s 已登记问题索引，本次关联 %d 项研究实验。原有审批与实验不变。" % (args.id, count))
        else:
            data = outline.trees(project, tid=args.id)
            if args.overview:
                data = [outline.overview(t) for t in data]
                _emit(data, args.json, None if args.json else outline.render_overview(data))
            else:
                _emit(data, args.json, None if args.json else outline.render(data))
        return 0
    if a == "dispatch":
        from .planning import chat_dispatch
        result = chat_dispatch(project, args.prompt, title=args.title, budget=args.budget,
                               owner=args.owner, related=as_list(args.related), root=args.root, mainline=args.mainline)
        _emit(result, args.json, "%s派活 %s（%s），请先读原话、已答问题与最新反馈" % (
            "沿用" if result.get("reused") else "已登记", result["task_id"], result["note_id"]))
        return 0
    if a == "tree":
        from .inquiry import threads, render
        data = threads(project)
        _emit(data, args.json, None if args.json else render(data))
        return 0
    if a == "new":
        fields: Dict[str, Any] = {}
        if kind in records.THOUGHT_KINDS and args.proposed_by:
            fields["proposed_by"] = args.proposed_by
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
    if records.kind_of(args.id) != kind:
        raise RHError("命令与记录类型不匹配")
    if a == "show":
        _, _, p = records.load(project, args.id)
        if records.restricted_file(project, p):
            if kind == "task":
                from . import outline
                print(outline.render(outline.trees(project, tid=args.id)))
                return 0
            raise RHError("记录的实验依据已移出活动账本")
        print(p.read_text(encoding="utf-8"))
        return 0
    if a == "log":
        records.update(project, args.id, log=args.text)
        print("已记录到 %s" % args.id)
        return 0
    if a == "feedback":
        meta, _, _ = records.load(project, args.id)
        if not meta.get("dispatch") or meta["status"] in ("done", "cancelled"):
            raise RHError("请指定尚未结束的派活任务")
        records.feedback_task(project, args.id, args.text, by=os.environ.get("RH_AGENT") or "ai", via="chat")
        print("%s 已记下聊天修改意见，请按新要求重新核查和送审" % args.id)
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
        if kind == "task":
            protected = {"dispatch", "human_plan", "approved_at", "approved_by", "approved_via"}
            if protected.intersection(set(fields) | set(add)):
                raise RHError("派活与方案请通过 task dispatch、plan 或 feedback 更新")
            task = records.load(project, args.id)[0]
            if task.get("dispatch"):
                if {"write_scope", "acceptance", "status"}.intersection(add) or {"write_scope", "acceptance"}.intersection(fields):
                    raise RHError("派活的执行范围与验收条件请随方案一起提交")
                if fields.get("status") == "in_progress" and task["dispatch"].get("mode") == "plan_first":
                    records.check_dispatch_approval(project, args.id)
        records.update(project, args.id, fields=fields, add=add, log=args.log)
        print("%s 已更新" % args.id)
        return 0
    if a == "approve":
        records.require_human("批准任务")
        meta, _, _ = records.load(project, args.id)
        if not as_list(meta.get("write_scope")):
            print("提示：该任务没有 write_scope；Agent 仍不能获得写权限。", file=sys.stderr)
        records.approve_task(project, args.id, args.note, selected=args.only)
        print("%s 已批准" % args.id)
        return 0
    if a == "plan":
        ws = as_list(args.write_scope) if args.write_scope is not None else None
        updated = records.submit_task_plan(
            project, args.id, summary=args.summary, design=args.design,
            guardrails=args.guardrail, cost=args.cost, write_scope=ws, acceptance=args.accept,
            evidence=args.evidence,
        )
        _emit(updated, args.json, "%s 人话方案已提交到看板，等待人类确认批准" % args.id)
        if updated.get("dispatch") and not (updated["human_plan"].get("review") or {}).get("outline"):
            print("本版未附问题分支。多轮委托请用 rh task tree 核对总问题与未覆盖项，补关联可用 rh task map。", file=sys.stderr)
        _milestone(project, "%s 方案送审" % args.id)
        from . import briefing, hub
        if briefing.pending(updated) and not args.json:
            print("拍板前可在看板复制给 Gemini 讲解并复核。完整提示词用 rh relay %s 查看。" % args.id)
            if hub.published_board_has(project, briefing.label(updated)):
                print(briefing.summary_prompt(updated))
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

def _milestone(project: Path, reason: str) -> None:
    """Relay milestones reach the public hub without the researcher asking. Never fails the command."""
    from . import hub
    note = hub.after(project, reason)
    if note:
        print(note, file=sys.stderr)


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
        n.add_argument("--task", help="关联任务或看板派活编号（如 T018）")
        n.add_argument("--question", help="回应的人类疑问或追问编号（如 Q001 / N0011）")
        n.add_argument("--why-human", help="人话起因：当时为什么要做这个实验（给看板人类看）")
        n.add_argument("--how-brief", help="大概怎么做：一句话说清拿谁和谁在什么库上比（不塞杂乱超参）")
        n.add_argument("--guardrail", action="append", default=[], help="AI 替人类默认把关的关键防误解设定（可重复 1-4 条）")
        n.add_argument("--headline-metric", action="append", default=[], help="看板首页优先展示的核心指标名（可重复 1-4 个）")
        n.add_argument("--category", choices=("research", "infra"), help="research=课题实验，infra=框架/工具测试")
        n.add_argument("--expect", help="跑之前写下预期（explore 实验必填；结果出来后对照找“意外”）")
        n.add_argument("--lens", help="本实验用的体检镜头（rh playbook lenses），便于统计探索覆盖面")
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
    m.add_argument("--table", action="append", default=[], help="关键结果表文件（csv/tsv/md）")
    m.add_argument("--headline-metric", action="append", default=[], help="看板优先展示的核心指标名")
    m.add_argument("--checkpoint", action="append", default=[])
    c = s.add_parser("close")
    c.add_argument("id")
    c.add_argument("--verdict", required=True, choices=ledger.VERDICTS)
    c.add_argument("--conclusion", required=True)
    c.add_argument("--observed", help="可复核的结果与切片")
    c.add_argument("--attribution", help="原因推断及尚不能排除的解释")
    c.add_argument("--takeaway", help="给人类看的大白话结论笔记（直接回答最初的问题）")
    c.add_argument("--guardrail", action="append", default=[], help="补充关键防误解设定")
    c.add_argument("--next")
    dg = s.add_parser("digest", help="补充或更新看板人类速读摘要与关键防误解设定")
    dg.add_argument("id")
    dg.add_argument("--why-human", help="当时为啥做（大白话）")
    dg.add_argument("--how-brief", help="大概怎么做（大白话）")
    dg.add_argument("--guardrail", action="append", help="AI 替人类把关的关键设定（可重复 1-4 条）")
    dg.add_argument("--replace-guardrails", action="store_true", help="覆盖而非追加关键设定")
    dg.add_argument("--takeaway", help="人话结论笔记（直接回答当时的问题）")
    dg.add_argument("--headline-metric", action="append", help="看板优先展示的核心指标（1-4 个）")
    dg.add_argument("--display", help="简短标题和可视化对照表 JSON 文件")
    for op in ("archive", "restore"):
        sub = s.add_parser(op, help="按人类点名的编号回收或恢复实验")
        sub.add_argument("ids", nargs="+")
        if op == "archive":
            sub.add_argument("--keep-protected", action="store_true", help="含权重、数据或链接的实验原地保留文件，仅移出活动账本")
    dg.add_argument("--category", choices=("research", "infra"))
    dg.add_argument("--task")
    dg.add_argument("--question")
    dg.add_argument("--tag", action="append")
    dg.add_argument("--json", action="store_true")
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
    if a in ("archive", "restore"):
        result = collection.change_experiments(project, args.ids, a, source="bin" if a=="restore" else "active",
                                               keep_protected=getattr(args, "keep_protected", False))
        print("%s %d 项" % ("已移入回收站" if a=="archive" else "已恢复", len(result["ids"])))
        if result["kept"]:
            print("原地保留受保护文件　" + "、".join(result["kept"]))
        return 0
    if a in ("new", "start"):
        cmd = list(args.command or [])
        if cmd and cmd[0] == "--":
            cmd = cmd[1:]
        # several argv tokens → keep each token intact (shell-quote them); one token → a shell string
        command = shlex.join(cmd) if len(cmd) > 1 else (cmd[0] if cmd else None)
        meta = ledger.new(project, args.title, args.kind, args.purpose, command or None, args.hypothesis,
                          args.baseline, args.compare_to, args.config, parse_kv(args.param), args.dataset,
                          args.tag, args.cwd, args.metrics_file, task=args.task, question_ref=args.question,
                          why_human=args.why_human, how_brief=args.how_brief, guardrails=args.guardrail,
                          headline_metrics=args.headline_metric, category=args.category,
                          expectation=args.expect, lens=args.lens)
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
                                  args.badcase, args.checkpoint, tables=args.table,
                                  headline_metrics=args.headline_metric)
        print(json.dumps(meta.get("metrics"), ensure_ascii=False, indent=2))
        return 0
    if a == "close":
        meta = ledger.close(project, args.id, args.verdict, args.conclusion, args.next, args.observed,
                            args.attribution, takeaway=args.takeaway, guardrails=args.guardrail)
        print("%s 已复盘：%s" % (meta["id"], args.verdict))
        hd = meta.get("human_digest") or {}
        if ledger.infer_category(meta) == "research" and not hd.get("takeaway"):
            print("提示（看板人类友好约束）：建议补充 `rh exp digest %s --why-human \"…\" --how-brief \"…\" --guardrail \"…\" --takeaway \"…\"` 让人类一眼看懂本次实验来龙去脉。" % meta["id"])
        task = meta.get("task")
        if task and not any(e.get("task") == task and e.get("status") in ("planned", "running")
                            for e in ledger.list_exps(project)):
            _milestone(project, "%s 本轮实验全部复盘" % task)  # the author can now read the round for its harvest
        return 0
    if a == "digest":
        display = None
        if args.display:
            try:
                display = collection.validate_display(json.loads(Path(args.display).read_text(encoding="utf-8")))
            except (ValueError, OSError) as exc:
                raise RHError("无法读取展示配置：%s" % exc) from exc
        meta = ledger.set_digest(
            project, args.id, why_human=args.why_human, how_brief=args.how_brief,
            guardrails=args.guardrail, takeaway=args.takeaway, headline_metrics=args.headline_metric,
            category=args.category, task=args.task, question_ref=args.question,
            add_tags=args.tag, replace_guardrails=args.replace_guardrails, display=display,
        )
        _emit(meta, args.json, "%s 人类速读摘要已更新" % meta["id"])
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
    i.add_argument("--confirm-batches", action="store_true", help="按主线和子问题送审，只允许登记本批获批的研究实验")
    i.add_argument("--apply-plan", action="store_true", help="执行 research/ADOPTION_PLAN.md（人类）")
    i.add_argument("--undo-adoption", action="store_true")
    i.add_argument("--rescan", action="store_true")
    i.add_argument("--json", action="store_true")

    st = sub.add_parser("status", help="当前阶段、阻塞决策、下一步")
    st.add_argument("--json", action="store_true")
    data = sub.add_parser("data", help="复用有来源、版本和适用范围的数据核查").add_subparsers(dest="action", required=True)
    find = data.add_parser("find", help="只读匹配库名或别名，核对小型依据文件")
    find.add_argument("query", nargs="?", default="")
    find.add_argument("--use", choices=("pair", "split", "confirm"), default="pair")
    find.add_argument("--version", help="与原记录的版本说明逐字比对")
    find.add_argument("--base", help="显式指定本地数据根目录，仅核对已登记的小型清单")
    find.add_argument("--json", action="store_true")
    record = data.add_parser("record", help="追加可复用的本地核查证据")
    record.add_argument("--file", required=True)
    record.add_argument("--base", help="已核实的本地原始发布根目录")
    sub.add_parser("check", help="目录卫生与记录一致性检查").add_argument("--json", action="store_true")
    g = sub.add_parser("gate", help="门禁：charter | baseline NAME | idea ID | pain PAIN-xxx | method | ledger")
    g.add_argument("name")
    g.add_argument("arg", nargs="?")
    g.add_argument("--json", action="store_true")
    t = sub.add_parser("trail", help="打印证据链")
    t.add_argument("id")
    t.add_argument("--json", action="store_true")

    nxt = sub.add_parser("next", help="基于现有证据给出候选下一步（只读）")
    nxt.add_argument("--json", action="store_true")
    hand = sub.add_parser("handoff", help="起草给另一个 Agent 的本地接力提示词，不调用模型")
    hand.add_argument("to", choices=["agy", "codex"])
    hand.add_argument("--goal", required=True)
    hand.add_argument("--about", help="要交接的记录编号，用逗号分隔")
    hand.add_argument("--task", help="明确委托执行时填写已批准任务编号")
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
                      ("consult", "接力包：执笔方（Gemini 网页版 / Claude 云端 / Agy）出方案或收获，本地助手审稿，最多退回一次"),
                      ("relay", "接力进度：现在轮到谁、研究员要转发的原话；设定默认执笔方"),
                      ("hub", "公开仓库枢纽：把研究记录推到 GitHub，让网页端和云端助手读到"),
                      ("look", "请研究员看图：AI 说清正常和反常的样子，研究员判断"),
                      ("gradient", "按主线查看、记录或归纳意外线索"),
                      ("note", "人类笔记（持久、Agent 会读）"), ("direction", "研究方向演化"),
                      ("timeline", "研究时间线（想了什么→做了什么→学到什么）"),
                      ("dash", "Web 看板"), ("doctor", "环境自检"),
                      ("constraint", "硬约束：每一步都必须遵守"),
                      ("finding", "发现：实验里和预期不一样的东西（研究员标红/删除/批注）"),
                      ("pain", "痛点：四条标准逐条取证，研究员裁决"),
                      ("playbook", "探索与分析套路库（种子 · 本机通用 · 本课题）"),
                      ("pack", "领域包：领域专属内容装进本课题")):
        q = sub.add_parser(name, help=hlp, add_help=False)
        q.add_argument("rest", nargs=argparse.REMAINDER)
    return p


PASSTHROUGH = ("call", "lit", "cards", "drpack", "web", "consult", "relay", "hub", "look", "gradient", "atlas", "note", "direction", "timeline", "dash", "doctor",
               "constraint", "finding", "pain", "playbook", "pack")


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
    if cmd == "consult":
        from . import consult

        return consult.main(rest)
    if cmd == "relay":
        from . import relay
        return relay.main(rest)
    if cmd == "hub":
        from . import hub
        return hub.main(rest)
    if cmd == "gradient":
        from . import gradients
        return gradients.main(rest)
    if cmd == "look":
        from . import looks

        return looks.main(rest)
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
    if cmd == "constraint":
        from . import constraints

        return constraints.main(rest)
    if cmd in ("finding", "pain"):
        from . import findings

        return findings.main(rest, kind=cmd)
    if cmd == "playbook":
        from . import playbook

        return playbook.main(rest)
    if cmd == "pack":
        from . import playbook

        return playbook.pack_main(rest)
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
                rep = workspace.init(target, args.title, confirm_batches=args.confirm_batches)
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
                    if "research/project.md" in rep["created"]:
                        print("\n下一步：补全 research/project.md，然后 rh gate charter")
                    else:
                        print("\n已保留原有课题资料。用 rh next 查看建议，重新打开助手会话以载入更新。")
            return 0
        if cmd in ("next", "handoff"):
            from . import inquiry
            project = _project(args)
            if cmd == "handoff":
                print(inquiry.handoff(project, args.to, args.goal, as_list(args.about), args.task))
            else:
                advice = inquiry.suggest(project, status.compute(project, refresh=False))
                _emit(advice, args.json, inquiry.explain(advice))
            return 0
        if cmd == "status":
            st = status.compute(_project(args))
            _emit(st, args.json, None if args.json else status.render(st))
            return 0
        if cmd == "data":
            from . import datachecks
            if args.action == "record":
                print("新增 %d 条数据核查" % datachecks.record(_project(args), args.file, args.base))
            else:
                result = datachecks.find(_project(args), args.query, args.use, args.version, args.base)
                _emit(result, args.json, None if args.json else datachecks.render(result, not args.query))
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
