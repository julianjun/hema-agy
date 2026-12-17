"""lab — a small research notebook shared by Gemini (agy), Codex and you.

Day to day you mostly talk to the assistants and look at the dashboard; these commands
are what they (and you) run underneath.  `lab help` lists them in plain words.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from .core import TOOL_ROOT, LabError, P, atomic_write, find_root, norm_item, norm_round, now, read_text, \
    require_human, running_under_agent, short, write_json
from . import board, data, lines, rounds

HELP = """常用（大部分时候你只需要和两个助手说话、看看板）：
  lab                     现在轮到谁、等你决定什么
  lab dash                打开看板（批准实验、挑线索、看数据集都在这里）
  lab new "原话" [--from L3]   开新一轮，逐字记下你的话（--from：点名沿某条线索深挖）
  lab open gemini|claude|codex   用规定的模型打开助手（gemini 默认 Neon medium，--deep 用 Neon high 出方案。claude 仅 Opus 5.5 Medium）

你本人才能做的（助手会被拒绝）：
  lab approve R3 E1 E3 [--hold E2] [--drop E4] [--confused E2 "哪里没懂"]
  lab pick R3 D2           选 Gemini 给的方向
  lab keep R3 O2 star|keep|drop ["为什么"]   把发现收进线索库
  lab trash R3 [E2] --why "原因"   放进回收站（lab restore R3 恢复整轮）
  lab data verdict 数据集 分割 no "标注不全"
  lab answer R3 E2 "你的回答"     回答 Codex 跑实验时停下来问你的问题

助手常用：
  lab show R3 [plan|review|results|obs|check]    lab check R3
  lab resources    查看显存、CPU、内存和运行中的实验
  lab run R3 E1 --gpu 0,1 --data 数据集A -- python src/train.py ...   lab runs [R3]
  lab ask codex review|search|check R3   lab ask codex search I2（idea 查撞车）   lab ask codex "问题"
  lab ask gemini observe|reply|explain R3 [E2]  lab ask gemini "问题"   （助手发起有次数上限）
  lab recall R3 "应该能搜到的题目" …    （Gemini 登记召回清单，Codex 看不到）
  lab data [new 名字]   lab papers "关键词"   lab lit search|verify|local "..."   lab lens "关键词"
  lab sync [-m 说明]   lab doctor [--live]   lab init [新目录]
"""


def _p() -> P:
    return P(find_root())


def cmd_status(a) -> int:
    print(board.status_text(_p()))
    return 0


def cmd_new(a) -> int:
    p = _p()
    words = " ".join(a.words).strip()
    rid = rounds.new_round(p, words, who=a.by, from_lead=a.from_lead or "")
    print("已开 %s，原话记在 research/rounds/%s/ask.md。" % (rid, rid))
    print("下一步：%s" % rounds.stage(p, rid)["label"])
    return 0


def cmd_show(a) -> int:
    p = _p()
    d = p.round_dir(a.round, include_trash=True)
    part = (a.part or "").lower()
    names = {"ask": "ask.md", "plan": "plan.md", "review": "review.md", "results": "results.md", "obs": "observations.md",
             "observations": "observations.md", "check": "check.md", "search": "search.md", "explain": "explain.md",
             "directions": "directions.md", "reply": "reply.md"}
    if part == "facts":
        print(rounds.facts(p, d.name))
        return 0
    if part:
        if part not in names:
            raise LabError("可以看：%s" % " / ".join(sorted(names)))
        print(read_text(d / names[part]) or "（还没有 %s）" % names[part])
        return 0
    actions = rounds.stages(p, d.name) if d.parent == p.rounds else [{"label": "在回收站"}]
    print(d.name, " · ".join(a["label"] for a in actions))
    for n in ("ask.md", "directions.md", "plan.md", "review.md", "approval.json", "results.md", "observations.md",
              "check.md", "reply.md"):
        if (d / n).is_file():
            print("  ✓ %s" % n)
    ap = rounds.decisions(p, d.name)
    if (d / "plan.md").is_file():
        plan = rounds.parse_plan(read_text(d / "plan.md"))
        print("\n方案第 %d 版：%s" % (plan["version"], plan["title"]))
        for c in plan["cards"]:
            state = rounds.APPROVAL_STATES.get(ap.get(c["id"], {}).get("state", ""), "未决定")
            if ap.get(c["id"], {}).get("changed"):
                state = "已改，需重新批准"
            print("  %s · %s  〔%s〕 %s" % (c["id"], c["title"], state, c["fields"].get("代价", "")))
        print("\n全文：lab show %s plan    看板里更好读：lab dash" % d.name)
    return 0


def cmd_check(a) -> int:
    p = _p()
    rid = norm_round(a.round)
    d = p.round_dir(rid)
    bad = False
    if (d / "plan.md").is_file():
        lint = rounds.lint_plan(p, rid)
        print("方案：%d 个实验，预计合计约 %s 小时%s" % (len(lint["cards"]), lint["hours"],
                                                "" if lint["hours_complete"] else "（有的卡片没写时长）"))
        for eid, probs in lint["cards"].items():
            if probs:
                bad = True
                print("  ✗ %s：%s" % (eid, "；".join(probs)))
        bad |= bool(lint["pending"])
        for w in lint["warnings"]:
            print("  ! %s" % w)
    if (d / "search_brief.md").is_file():
        errors, warns = rounds.lint_brief(read_text(d / "search_brief.md"))
        for m in errors:
            bad = True
            print("  ✗ 检索任务：%s" % m)
        for m in warns:
            print("  ! 检索任务：%s" % m)
        if not rounds.recall_titles(p, rid):
            print("  ! 检索任务：没登记召回清单。用 lab recall %s \"应该能搜到的题目\" … 登记（Codex 看不到，搜完自动对照）" % rid)
        if (d / "search.md").is_file():
            r = rounds.recall_report(p, rid, read_text(d / "search.md"))
            if r:
                print("  · %s" % rounds.describe_recall(r))
    if (d / "review.md").is_file():
        for m in rounds.lint_review(p, read_text(d / "review.md")):
            bad = True
            print("  审稿 ! %s" % m)
    if (d / "results.md").is_file():
        res = rounds.parse_results(read_text(d / "results.md"))
        ok = rounds.approved(p, rid)
        extra = [e for e in res if e not in ok and "回收站" not in res[e]["title"]]
        if extra:
            bad = True
            print("  ✗ 结果里有没批准的实验：%s（未批准的不能跑）" % "、".join(extra))
        for e in ok:
            if e not in res:
                print("  · %s 还没有结果" % e)
            elif not res[e]["final"]:
                print("  · %s 状态「%s」：写成 完成 / 部分完成 / 没跑 / 停下问你 之一" % (e, res[e]["state"] or "空"))
        for eid, message in rounds.reminders(p, rid).items():
            print("  ! %s %s" % (eid, message))
    if (d / "check.md").is_file():
        check_text = read_text(d / "check.md")
        missed = rounds.parse_check_missed(check_text)
        if not rounds.candidate_ids(check_text) and "无明显遗漏" not in missed:
            print("  ✗ 核对缺补漏记录，请列出 M 候选或写明无明显遗漏。")
            bad = True
    from .media import evidence_errors
    for problem in evidence_errors(p, rid):
        print("  ✗ " + problem)
        bad = True
    for oid, state in rounds.observation_states(d).items():
        if state["gaps"]:
            print("  · %s %s" % (oid, "；".join(state["gaps"])))
            if (d / (state["code"] + ".md")).is_file():
                bad = True
    print("有条目待补，其他项可继续。" if bad else "检查完成。")
    return 1 if bad else 0


def _split_ids(xs: Optional[List[str]]) -> List[str]:
    out = []
    for x in xs or []:
        out += [y for y in re.split(r"[,，\s]+", x) if y]
    return out


def cmd_approve(a) -> int:
    p = _p()
    rid = norm_round(a.round)
    decisions = {}
    for e in _split_ids(a.exps):
        decisions[e] = ("approved", a.note or "")
    for e in _split_ids(a.hold):
        decisions[e] = ("hold", a.note or "")
    for e in _split_ids(a.drop):
        decisions[e] = ("dropped", a.note or "")
    if a.confused:
        decisions[a.confused[0]] = ("confused", " ".join(a.confused[1:]))
    if not decisions:
        raise LabError("写上要批准的实验，例如：lab approve R3 E1 E3")
    desc = "，".join("%s→%s" % (k, rounds.APPROVAL_STATES[v[0]]) for k, v in decisions.items())
    require_human("在 %s 记下你的决定：%s" % (rid, desc), a.yes)
    rounds.decide(p, rid, decisions, via="terminal")
    print("已记下。%s" % rounds.stage(p, rid)["label"])
    return 0


def cmd_pick(a) -> int:
    p = _p()
    rid = norm_round(a.round)
    d = p.round_dir(rid)
    if not (d / "directions.md").is_file():
        raise LabError("%s 没有待选的方向。" % rid)
    pick = a.choice.upper()
    require_human("%s 选方向 %s" % (rid, pick), a.yes)
    write_json(d / "choice.json", {"pick": pick, "note": " ".join(a.note or []), "at": now(), "via": "terminal"})
    print("已记下。在 agy 里说：「%s」" % rounds.stage(p, rid)["say"])
    return 0


def cmd_recall(a) -> int:
    p = _p()
    from .ask import search_target
    key = search_target(p, a.key)[0]
    if a.titles:
        rounds.set_recall(p, key, a.titles)
        print("已登记 %d 篇（存在本机 .lab/recall/，Codex 检索时看不到；搜完 lab 会自动对照）。" % len(a.titles))
    else:
        titles = rounds.recall_titles(p, key)
        print("\n".join("· " + t for t in titles) or "还没登记。")
    return 0


def cmd_answer(a) -> int:
    p = _p()
    rid = norm_round(a.round)
    text = " ".join(a.text).strip()
    require_human("回答 Codex 在 %s %s 的问题：%s" % (rid, a.exp, short(text, 60)), a.yes)
    rounds.answer(p, rid, a.exp, text, via="terminal")
    print("已记下。%s" % rounds.stage(p, rid)["label"])
    return 0


def cmd_keep(a) -> int:
    p = _p()
    if a.level not in lines.LEVELS:
        raise LabError("选 star（值得关注）/ keep（留档）/ drop（不要）。")
    require_human("把 %s %s 标成 %s" % (a.round, a.obs, lines.LEVELS[a.level]), a.yes)
    row = lines.keep(p, a.round, a.obs, a.level, " ".join(a.why or []), via="terminal")
    print("已记下：%s %s" % (row["id"], lines.LEVELS[a.level]))
    return 0


def cmd_lines(a) -> int:
    p = _p()
    lines.render(p)
    print(read_text(p.lines_md))
    return 0


def cmd_trash(a) -> int:
    p = _p()
    why = a.why or ""
    if a.exp:
        require_human("把 %s %s 放进回收站（相关结果、观察和线索都不再给助手看）" % (a.round, a.exp), a.yes)
        rounds.trash_exp(p, a.round, a.exp, why)
    else:
        require_human("把整轮 %s 放进回收站" % a.round, a.yes)
        rounds.trash_round(p, a.round, why)
    print("已放进回收站。原始运行输出（runs/）没有动。")
    return 0


def cmd_restore(a) -> int:
    p = _p()
    require_human("从回收站恢复 %s" % a.round, a.yes)
    rounds.restore_round(p, a.round)
    print("已恢复。")
    return 0


RUN_OPTS = ("--data", "--name", "--note", "--gpu")


def parse_run(argv: List[str]) -> argparse.Namespace:
    """`lab run R3 E1 [--data A,B] [--name x] [--note …] [--gpu 0,1] [--detach] [--] command …`

    Options are read only before the command; everything after `--` (or after the first token that
    is not one of ours) belongs to the command, so `python train.py --data x` keeps its own flags."""
    if len(argv) < 2:
        raise LabError("用法：lab run R3 E1 --data 数据集A -- python src/train.py …")
    ns = argparse.Namespace(cmd="run", fn=cmd_run, round=argv[0], exp=argv[1], data=None, name=None, note=None,
                            detach=False, gpu=None)
    rest = argv[2:]
    i = 0
    while i < len(rest):
        t = rest[i]
        if t == "--":
            i += 1
            break
        if t == "--detach":
            ns.detach = True
            i += 1
            continue
        key = next((o for o in RUN_OPTS if t == o or t.startswith(o + "=")), None)
        if not key:
            break
        if t == key:
            if i + 1 >= len(rest):
                raise LabError("%s 后面要写值" % key)
            setattr(ns, key[2:], rest[i + 1])
            i += 2
        else:
            setattr(ns, key[2:], t.split("=", 1)[1])
            i += 1
    ns.cmd_argv = rest[i:]
    return ns


def cmd_run(a) -> int:
    from . import runs
    p = _p()
    cmd = list(a.cmd_argv)
    res = runs.start(p, a.round, a.exp, cmd, name=a.name or "", data=a.data or "", detach=a.detach,
                     note=a.note or "", gpu=a.gpu or "")
    meta = res["meta"]
    rel = res["dir"].relative_to(p.root)
    if meta.get("data_warning"):
        print("⚠️ %s" % meta["data_warning"], file=sys.stderr)
    if a.detach:
        print("已在后台启动：%s（输出写在这里，用 lab runs %s 看状态）" % (rel, meta["round"]))
        return 0
    print("\n[%s] %s，用时 %s 分钟，输出在 %s" % (meta["exp"], "完成" if meta.get("exit_code") == 0 else
                                           "失败（退出码 %s）" % meta.get("exit_code"), meta.get("minutes"), rel))
    return int(meta.get("exit_code") or 0)


def cmd_resources(a) -> int:
    from .system import render_resources, system_status
    print(render_resources(system_status(_p())))
    return 0


def cmd_runs(a) -> int:
    from . import runs
    p = _p()
    rows = runs.list_runs(p, a.round)
    if not rows:
        print("还没有运行记录。")
    for r in rows:
        binding = "[GPU %s] " % r["cuda"] if r.get("cuda") else ""
        print("%s %s %-28s %-8s %s分钟  %s%s" % (
            r["round"], r["exp"], r["run"], r.get("status"), r.get("minutes", "-"),
            binding, short(r.get("cmd_text", ""), 60)))
    return 0


def cmd_ask(a) -> int:
    from . import ask
    p = _p()
    rest = list(a.rest)
    who = a.who
    if who == "gemini" and running_under_agent() and not a.requested:
        raise LabError("默认不由助手消耗 Gemini 额度。只有本次研究员明确要求调用时才能声明 --requested。")
    jobs = {"codex": ("review", "search", "check"), "gemini": ("observe", "reply", "explain")}[who]
    if rest and rest[0] in jobs:
        job = rest[0]
        if len(rest) < 2:
            raise LabError("写上轮次，例如：lab ask %s %s R3" % (who, job))
        rid = rest[1] if (who, job) == ("codex", "search") else norm_round(rest[1])
        if who == "codex":
            res = ask.ask_codex(p, job, rid)
        else:
            res = ask.ask_gemini(p, job, rid, exps=rest[2:])
    else:
        q = " ".join(rest)
        res = ask.ask_codex(p, "ask", None, q) if who == "codex" else ask.ask_gemini(p, "ask", None, q)
        if res["status"] in ("ok", "partial"):
            print(res["answer"].strip() + "\n")
    print(ask.describe(res, "Codex" if who == "codex" else "Gemini"))
    return 0 if res["status"] == "ok" else 3


def cmd_open(a) -> int:
    from . import ask
    p = _p()
    if running_under_agent():
        raise LabError("lab open 是给研究员在自己终端里用的。助手之间需要对方时用 lab ask（有次数上限）。")
    if a.who == "claude":
        require_human("本次使用 agy 里的 Claude Opus 5.5 Medium", assume_yes=True)
    argv = ask.interactive_argv(p, a.who, a.deep)
    print("启动：%s" % " ".join(argv))
    os.chdir(str(p.root))
    try:
        os.execvp(argv[0], argv)
    except OSError as exc:
        raise LabError("没能启动 %s：%s（装好了吗？lab doctor 可以检查）" % (argv[0], exc))
    return 0


def cmd_data(a) -> int:
    p = _p()
    sub = a.args[0] if a.args else "list"
    if sub == "list":
        notes = data.notes(p)
        if not notes:
            print("还没有数据集笔记。让 Codex 按 lab-data 技能整理：『按 lab-data 技能把服务器上的数据集整理成笔记』")
        for n in notes:
            v = "；".join("%s%s" % (t, "✓" if x.get("ok") else "✗") for t, x in n["verdicts"].items())
            print("· %-24s %s %s" % (n["name"], short(n["one"], 50), ("［你的判断：%s］" % v) if v else ""))
        return 0
    if sub == "new":
        path = data.new_note(p, " ".join(a.args[1:]))
        print("已建好笔记：%s" % path.relative_to(p.root))
        return 0
    if sub == "show":
        slug = data.slug_of(" ".join(a.args[1:]))
        print(read_text(p.datasets / ("%s.md" % slug)) or "没有这个数据集。")
        return 0
    if sub == "verdict":
        if len(a.args) < 4 or a.args[3].lower() not in ("ok", "no", "yes", "适合", "不适合"):
            raise LabError("用法：lab data verdict 数据集 任务 ok|no \"理由\"")
        slug, task, okw = data.slug_of(a.args[1]), a.args[2], a.args[3].lower()
        ok = okw in ("ok", "yes", "适合")
        why = " ".join(a.args[4:])
        require_human("记下你的判断：%s %s做%s" % (slug, "适合" if ok else "不适合", task), a.yes)
        data.set_verdict(p, slug, task, ok, why, via="terminal")
        print("已记下。以后方案用它做%s时会%s。" % (task, "照常" if ok else "提醒冲突"))
        return 0
    raise LabError("lab data [list | new 名字 | show 名字 | verdict 名字 任务 ok|no 理由]")


def cmd_papers(a) -> int:
    from . import papers
    res = papers.search(" ".join(a.query), top=a.top, venue=a.venue or "", year_from=a.since or 0, tier=a.tier or "")
    if not res:
        print("没找到。换几个英文关键词试试（离线库只有英文题目）。")
    for r in res:
        tag = "" if r["tier"] == "accepted" else " [%s]" % r["tier"]
        print("· %s %s%s  %s" % (r["venue"], r["year"], tag, r["title"]))
        if a.abstract and r["abstract"]:
            print("    " + short(r["abstract"], 300))
        if r["url"]:
            print("    " + r["url"])
    return 0


def cmd_lit(a) -> int:
    from . import lit
    q = " ".join(a.query)
    if a.mode == "local":
        from .core import project
        hits = lit.local(project(), q, limit=a.top * 2)
        for h in hits:
            print("· %s:%d  %s" % (h["file"], h["line"], short(h["text"], 200)))
        if not hits:
            print("以前的检索记录里没有。")
        return 0
    if a.mode == "verify":
        v = lit.verify(q)
        print("%s（相似度 %.2f）" % (v["verdict"], v["similarity"]))
        if v["match"]:
            m = v["match"]
            print("  最接近：%s · %s %s · %s" % (m["title"], m.get("venue") or "", m.get("year") or "", m.get("url") or ""))
        print("  各来源返回：%s" % v["per_source"])
        return 0
    res = lit.search(q, limit=a.top)
    for r in res["papers"][: a.top * 2]:
        print("· %s · %s %s · %s" % (r["title"], r.get("venue") or "", r.get("year") or "", r.get("url") or ""))
    print("各来源返回：%s" % res["per_source"])
    return 0


def cmd_lens(a) -> int:
    root = TOOL_ROOT / "toolkit"
    words = [w.lower() for w in a.words]
    hits = []
    for f in sorted(root.glob("*.md")):
        if f.name == "INDEX.md":
            continue
        text = read_text(f)
        low = text.lower()
        if all(w in low for w in words):
            m = re.search(r"^title:\s*(.+)$", text, re.M)
            hits.append((f.stem, m.group(1).strip() if m else f.stem))
    for stem, title in hits[:40]:
        print("· toolkit/%s.md  %s" % (stem, title))
    if not hits:
        print("没找到。目录见 toolkit/INDEX.md。")
    return 0


def cmd_sync(a) -> int:
    from . import sync
    p = _p()
    res = sync.sync(p, a.message or "lab: 更新研究记录 %s" % now(), dry_run=a.dry_run, push=not a.no_push)
    print(sync.describe_capacity(res["capacity"]))
    print(("已提交。" if res["committed"] else "") + ("已推送到 GitHub。" if res["pushed"] else "") + res["message"])
    return 0


def cmd_doctor(a) -> int:
    from . import doctor
    p = _p()
    if a.live and running_under_agent() and not a.requested:
        raise LabError("真实自检会扣额度，只有研究员明确要求时才能声明 --requested。")
    rows = doctor.checks(p, live=a.live)
    print(doctor.render(rows))
    return 1 if any(l == "fail" for l, _, _ in rows) else 0


def cmd_dash(a) -> int:
    from .dashboard import serve
    p = _p()
    from .core import load_config
    port = a.port or int(load_config(p)["dashboard"]["port"])
    serve(p, a.host, port)
    return 0


BRIEF_TEMPLATE = """---
topic: （待填：一句话课题）
venue: MICCAI 2027
deadline: 2027-02-26
deadline_note: 按往年估计，官方日期公布后改
---
# （待填：一句话课题）

## 研究员
- 刚入门的研究生，还没发过论文；靠 AI 帮忙，但每个决定自己拍板。
- 课题可以是任何算法方向，不绑定某个具体应用；看重想法本身新不新、有没有意思。
- 第一个目标：MICCAI 2027。之后：CVPR / ICCV / ECCV / AAAI / ICLR / ICML / NeurIPS，或 NMI、Nature Computational Science 这类看重算法的期刊。
- 不追求全自动：每个实验都要看得懂、设计合理、不出错，并且有机会撞到别人没想到的东西。

## 课题（待填：用你自己的话）
- 想解决什么问题：
- 为什么有意思：
- 现在知道什么、不知道什么：

## 资源（Codex 在服务器上核实后填）
- 显卡：
- 数据在哪：见 research/datasets/
- 每轮大概能花多少时间：

## 硬约束（只有研究员能改）
- 不用 Carbon 模型。
- 原始数据、医学图像、权重和密钥不上传 GitHub。
"""


def scaffold(root: Path) -> None:
    p = P(root)
    for d in (p.rounds, p.datasets, p.ideas, p.trash, root / "src", root / "exp", root / "configs"):
        d.mkdir(parents=True, exist_ok=True)
        if not any(d.iterdir()):
            (d / ".gitkeep").write_text("", encoding="utf-8")  # keep the empty folder in git
    if not p.brief.exists():
        atomic_write(p.brief, BRIEF_TEMPLATE)
    readme = p.datasets / "README.md"
    if not readme.exists():
        atomic_write(readme, "# 数据集笔记\n\n每个数据集一个文件，由助手按 lab-data 技能维护；"
                             "你对「适合做什么」的判断在看板「数据集」页，存在 _verdicts.json。\n")
        try:
            (p.datasets / ".gitkeep").unlink()
        except OSError:
            pass
    lines.render(p)
    if not p.config.exists():
        write_json(p.config, {"_说明": "只写需要改的项；完整默认值见 lab/core.py 的 DEFAULT_CONFIG"})


COPY = ["lab", "bin", "tools", "AGENTS.md", "GEMINI.md", "CLAUDE.md", ".agents", "guides", "toolkit", "papers",
        ".gitignore", "LICENSE", "README.md", "tests"]


def cmd_init(a) -> int:
    if a.dir:
        dest = Path(a.dir).expanduser().resolve()
        if dest.exists() and any(dest.iterdir()):
            raise LabError("%s 不是空目录。新课题请用一个新目录。" % dest)
        dest.mkdir(parents=True, exist_ok=True)
        for name in COPY:
            src = TOOL_ROOT / name
            if src.is_dir():
                shutil.copytree(str(src), str(dest / name), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            elif src.is_file():
                shutil.copy2(str(src), str(dest / name))
        scaffold(dest)
        subprocess.run(["git", "init", "-q"], cwd=str(dest))
        print("新课题目录已建好：%s\n下一步：cd 进去，编辑 research/BRIEF.md（或让 Gemini 陪你写），然后 git remote add origin <你的仓库>。" % dest)
        return 0
    root = Path.cwd()
    try:
        root = find_root()
    except LabError:
        pass
    scaffold(root)
    print("research/ 已就绪：%s" % (root / "research"))
    return 0


def build() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="lab", add_help=False)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("status"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("help"); s.set_defaults(fn=lambda a: print(HELP) or 0)
    s = sub.add_parser("new"); s.add_argument("words", nargs="+"); s.add_argument("--by", default="研究员")
    s.add_argument("--from", dest="from_lead"); s.set_defaults(fn=cmd_new)
    s = sub.add_parser("show"); s.add_argument("round"); s.add_argument("part", nargs="?"); s.set_defaults(fn=cmd_show)
    s = sub.add_parser("check"); s.add_argument("round"); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("approve"); s.add_argument("round"); s.add_argument("exps", nargs="*")
    s.add_argument("--hold", action="append"); s.add_argument("--drop", action="append")
    s.add_argument("--confused", nargs="+"); s.add_argument("--note"); s.add_argument("-y", "--yes", action="store_true")
    s.set_defaults(fn=cmd_approve)
    s = sub.add_parser("pick"); s.add_argument("round"); s.add_argument("choice"); s.add_argument("note", nargs="*")
    s.add_argument("-y", "--yes", action="store_true"); s.set_defaults(fn=cmd_pick)
    s = sub.add_parser("keep"); s.add_argument("round"); s.add_argument("obs"); s.add_argument("level")
    s.add_argument("why", nargs="*"); s.add_argument("-y", "--yes", action="store_true"); s.set_defaults(fn=cmd_keep)
    s = sub.add_parser("lines"); s.set_defaults(fn=cmd_lines)
    s = sub.add_parser("recall"); s.add_argument("key"); s.add_argument("titles", nargs="*"); s.set_defaults(fn=cmd_recall)
    s = sub.add_parser("answer"); s.add_argument("round"); s.add_argument("exp"); s.add_argument("text", nargs="+")
    s.add_argument("-y", "--yes", action="store_true"); s.set_defaults(fn=cmd_answer)
    s = sub.add_parser("trash"); s.add_argument("round"); s.add_argument("exp", nargs="?"); s.add_argument("--why")
    s.add_argument("-y", "--yes", action="store_true"); s.set_defaults(fn=cmd_trash)
    s = sub.add_parser("restore"); s.add_argument("round"); s.add_argument("-y", "--yes", action="store_true")
    s.set_defaults(fn=cmd_restore)
    s = sub.add_parser("run"); s.set_defaults(fn=cmd_run)  # parsed by parse_run (keeps the command's own flags)
    s = sub.add_parser("resources"); s.set_defaults(fn=cmd_resources)
    s = sub.add_parser("runs"); s.add_argument("round", nargs="?"); s.set_defaults(fn=cmd_runs)
    s = sub.add_parser("ask"); s.add_argument("--requested", action="store_true"); s.add_argument("who", choices=["codex", "gemini"]); s.add_argument("rest", nargs="+")
    s.set_defaults(fn=cmd_ask)
    s = sub.add_parser("open"); s.add_argument("who", choices=["codex", "gemini", "claude"]); s.add_argument("--deep", action="store_true")
    s.set_defaults(fn=cmd_open)
    s = sub.add_parser("data"); s.add_argument("args", nargs="*"); s.add_argument("-y", "--yes", action="store_true")
    s.set_defaults(fn=cmd_data)
    s = sub.add_parser("papers"); s.add_argument("query", nargs="+"); s.add_argument("--top", type=int, default=15)
    s.add_argument("--venue"); s.add_argument("--since", type=int); s.add_argument("--tier")
    s.add_argument("--abstract", action="store_true"); s.set_defaults(fn=cmd_papers)
    s = sub.add_parser("lit"); s.add_argument("mode", choices=["search", "verify", "local"]); s.add_argument("query", nargs="+")
    s.add_argument("--top", type=int, default=10); s.set_defaults(fn=cmd_lit)
    s = sub.add_parser("lens"); s.add_argument("words", nargs="+"); s.set_defaults(fn=cmd_lens)
    s = sub.add_parser("sync"); s.add_argument("-m", "--message"); s.add_argument("--dry-run", action="store_true")
    s.add_argument("--no-push", action="store_true"); s.set_defaults(fn=cmd_sync)
    s = sub.add_parser("doctor"); s.add_argument("--requested", action="store_true"); s.add_argument("--live", action="store_true"); s.set_defaults(fn=cmd_doctor)
    s = sub.add_parser("dash"); s.add_argument("--port", type=int); s.add_argument("--host", default="127.0.0.1")
    s.set_defaults(fn=cmd_dash)
    s = sub.add_parser("init"); s.add_argument("dir", nargs="?"); s.set_defaults(fn=cmd_init)
    s = sub.add_parser("_supervise"); s.add_argument("run_dir"); s.set_defaults(fn=None)
    return ap


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help"):
        print(HELP)
        return 0
    ap = build()
    try:
        a = parse_run(argv[1:]) if argv[:1] == ["run"] else ap.parse_args(argv or ["status"])
    except LabError as exc:
        print("✗ %s" % exc, file=sys.stderr)
        return 2
    if a.cmd == "_supervise":
        from .runs import supervise
        supervise(Path(a.run_dir))
        return 0
    try:
        return int(a.fn(a) or 0)
    except LabError as exc:
        print("✗ %s" % exc, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
