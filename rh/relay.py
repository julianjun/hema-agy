"""Who holds the baton now, and the exact words the researcher forwards.

The researcher is the only messenger between assistants. For every relay packet this module says
which step it is at, who acts next, what the researcher must do in one sentence, the message to
forward (ready to copy) and what to tell the local assistant once the reply is back. Nothing here
calls another model or writes research records, except the default author setting.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import briefing, consult, handoff, hub, records
from .util import RHError, find_project, rel

PLAN_STEPS = ["执笔方出方案", "Codex 审稿", "执笔方回应（仅有分歧时）", "Codex 终审", "你拍板分歧", "听讲解与批准方案", "Codex 执行"]
HARVEST_STEPS = ["执笔方收获与小结", "Codex 核对事实", "执笔方更正（仅读错时）", "完成"]
LOCAL = "Codex（本地助手）"


def _packet_path(project: Path, c: Dict[str, Any], name: str) -> str:
    return rel(consult.find(project, c["id"]) / name, project)


def _fresh(text: str) -> str:
    """Every author message opens as if to a stranger; hand-written ones may have forgotten to."""
    return text if any(w in text[:600] for w in ("全新的对话", "新对话", "所需背景")) else handoff.FRESH + "\n\n" + text


def _to_author(project: Path, c: Dict[str, Any], name: str, text: str, same_chat: str = "") -> Dict[str, str]:
    """The message for the author, by channel. name is PROMPT.md or RETURN-n.md (already pushed),
    or "" for a follow-up that exists only as text. same_chat is a shorter text for a chat that is
    still open and whose repository copy has not changed."""
    cfg = hub.load(project)
    cid, ch = c["id"], c.get("channel") or "gemini"
    repo_file = "%s/research/consult/%s/%s" % (cfg["mirror"], cid, name) if cfg and name else ""
    text = _fresh(text)
    if ch == "agy":
        reply = "%s/inbox/agy-%d.md" % (_packet_path(project, c, "").rstrip("/"), len(c.get("replies") or []) + 1)
        rules_ = ("你在服务器上，工作目录就是本课题。你可以读课题里的任何文件（例如运行 `rh status`、`rh task story %s`、"
                  "打开 experiments/ 下的记录），也必须联网检索。只写一个文件：把完整回复原样写到 `%s`。"
                  "不要改其他文件，不要运行会写记录的 rh 命令。写完告诉我。" % (c["line"], reply))
        message = ("请读 `%s` 并照做。" % _packet_path(project, c, name) + rules_) if name else rules_ + "\n\n" + text
        return {"message": message, "short": "", "how": "在服务器上开一个新的 Agy 会话，把下面整段发过去",
                "then": "agy 写好了 %s 的回复，请导入并处理：rh consult save %s --inbox" % (cid, cid)}
    if ch == "claude":
        if cfg:
            target = "`%s/%s-%d.md`" % (cfg["inbox"], cid, len(c.get("replies") or []) + 1)
            tail = ("把你的完整回复原样写成 %s，提交并推送到你自己的工作分支，不要改仓库里的其他文件，也不要开 PR。最后告诉我分支名。"
                    % target)
            message = ("请在仓库 %s 的 %s 分支读 `%s` 并照做（可以浏览整个仓库作为背景，只读）。" % (cfg["repo"], cfg["branch"], repo_file)
                       + tail) if name else ("请按下面的要求完成（可以浏览仓库 %s 作为背景，只读）。" % cfg["repo"] + tail + "\n\n" + text)
            then = "Claude 把 %s 的回复推到了分支 <分支名>。请导入并处理：rh consult save %s --from-branch <分支名>" % (cid, cid)
        else:
            message = "请按下面的要求完成，直接把完整回复发给我。\n\n" + text
            then = "这是 Claude 对 %s 的回复，请保存并处理：\n<把 Claude 的完整回复粘贴在这里>" % cid
        return {"message": message, "short": "", "how": "开一个新的 Claude 云端会话，把下面整段发过去", "then": then}
    how = "新开一个 Gemini 对话，打开深度研究或联网检索%s，再粘贴下面整段。" % (
        "；能导入 GitHub 仓库就先导入 %s（每次新对话都重新导入）" % cfg["repo"] if cfg else "")
    if same_chat:
        how += "原对话还开着、仓库也没更新时，也可以在原对话里只发补做清单。"
    elif cfg:
        how += "不要在旧对话里接着问：仓库已经更新，旧对话看到的是过期副本。"
    short = same_chat
    if cfg and repo_file and not same_chat:
        short = ("请先导入 GitHub 仓库 %s（%s 分支），然后打开 `%s`，严格按其中的要求和回复格式完成。"
                 "需要背景时随时读仓库里的其他文件。" % (cfg["repo"], cfg["branch"], repo_file))
    return {"message": text, "short": short, "how": how,
            "then": "这是 Gemini 对 %s 的回复，请保存并处理（整段原样保存，不要替我摘要）：\n<把 Gemini 的完整回复粘贴在这里>" % cid}


def _open_decisions(project: Path, c: Dict[str, Any]) -> List[str]:
    out = []
    for did in (c.get("decisions") or {}).values():
        try:
            if records.load(project, did)[0].get("status") == "open":
                out.append(did)
        except RHError:
            continue
    return out


class _Texts:
    """The packet's prompt and latest return letter, read only when a message needs them."""

    def __init__(self, project: Path, cid: str):
        self.project, self.pd = project, consult.find(project, cid)

    @property
    def prompt(self) -> str:
        return consult._for_web(self.project, (self.pd / "PROMPT.md").read_text(encoding="utf-8"))

    @property
    def return_text(self) -> str:
        files = sorted(self.pd.glob("RETURN-*.md"), key=lambda p: int(p.stem.split("-")[1]))
        return files[-1].read_text(encoding="utf-8") if files else ""


def baton(project: Path, cid: str, rows: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    project = Path(project)
    rows = consult.list_consults(project) if rows is None else rows
    c = next((x for x in rows if x["id"] == cid), None)
    if not c:
        raise RHError("找不到活动的接力包 %s（rh relay 查看全部）" % cid)
    d = _Texts(project, cid)
    author = c["advisor"]
    out: Dict[str, Any] = {"id": cid, "task": c["task"], "line": c["line"], "mode": c.get("mode") or "plan",
                           "channel": c.get("channel") or "gemini", "author": author, "send_to": "", "message": "",
                           "short": "", "how": "", "then": "", "decisions": []}
    if out["mode"] == "results":
        out["steps"] = HARVEST_STEPS
        _lint(project, c, out)
        if c["status"] == "built":
            out.update(step=0, holder="研究员", send_to=author, **_to_author(project, c, "PROMPT.md", d.prompt),
                       todo="把收获提示词转给 %s，拿回它的 JSON 回复" % author)
        elif c["status"] == "returned":
            out.update(step=2, holder="研究员", send_to=author, **_to_author(project, c, _last(project, c, "RETURN"), d.return_text),
                       todo="把 Codex 的事实核对转给 %s，请它更正后整份重发" % author)
        elif c["status"] == "imported" and c.get("first_analysis") is None and not c.get("checks"):
            out.update(step=1, holder=LOCAL, send_to=LOCAL, todo="对 Codex 说一句，让它核对事实",
                       message="请核对收获 %s，只防幻觉，不加你自己的解读：对照账本里的数值、方向、对照、编号和每项当时的做法。"
                               "小处读错的用 fix 就地改，摘原文片段，按它的口吻改正，不换成你的术语；整段建立在错误读数上才记 fact 退回；"
                               "把推测写成定论、把文献结果当成我们测到的、拿不同配置的数字直接比，记 note 并排标出。"
                               "解读和你想的不一样不算错，夸张的语气也不算错。按 research-copilot/references/relay.md 写核对 JSON 后"
                               "运行 rh consult check %s，核对完把结果入库并同步。" % (cid, cid))
        elif c["status"] == "imported":
            out.update(step=1, holder=LOCAL, send_to=LOCAL, todo="更正稿已导入，让 Codex 最后核对一次",
                       message="收获 %s 的更正稿已导入，请最后核对一次（rh consult check %s）。小处仍用 fix 就地改，其余只记录，不再退回。" % (cid, cid))
        else:
            out.update(step=3, holder="", todo="收获与小结已完成。可在看板「实验与结果」读本轮小结和线索")
        return out
    out["steps"] = PLAN_STEPS
    _lint(project, c, out)
    task = records.load(project, c["task"])[0]
    disp = task.get("dispatch") or {}
    if c["status"] == "built":
        out.update(step=0, holder="研究员", send_to=author, **_to_author(project, c, "PROMPT.md", d.prompt),
                   todo="把方案提示词转给 %s，拿回它的方案" % author)
    elif c["status"] == "replied" and not c.get("returns"):
        issues = c.get("issues") or []
        if issues:
            texts = consult.followup_texts(project, cid)
            out.update(step=0, holder="研究员", send_to=author, todo="回复有缺项，把补做要求转给 %s（或直接让 Codex 先审）" % author,
                       **_to_author(project, c, "", texts["full"], same_chat=texts["short"]), issues=issues)
            out["then"] = "补做回复带回后同样保存到 %s（整段原样保存）" % cid
        else:
            out.update(step=1, holder=LOCAL, send_to=LOCAL, todo="对 Codex 说一句，让它审稿",
                       message="请审阅接力包 %s（%s 写的方案）：按 research-copilot/references/relay.md，你只查对错，"
                               "不判断值不值得做，也不提新点子。核实引用、事实、硬线、能否解释和本轮时间预算；"
                               "“核实了引用”只说明原文这么写，不说明结论成立，文献结果不能当作不做的理由。"
                               "方案把外部结果当成已知事实、而它本可以用小实验测时，指出来。"
                               "先写值得做的地方，再逐条表态。分歧最多 3 条且要写类型，理想条件做不到不算分歧。"
                               "执笔方看不到本地数据：把我跟你说过的数据情况（照录，注明研究员说）和你核查到的事实写进 local_facts。"
                               "有分歧就生成退回意见给我转发；没有就直接起草方案送审。" % (cid, author))
    elif c["status"] == "returned":
        out.update(step=2, holder="研究员", send_to=author, **_to_author(project, c, _last(project, c, "RETURN"), d.return_text),
                   todo="把 Codex 的审稿意见转给 %s，请它回应一次（接受或反驳都行）" % author)
    elif c["status"] == "replied":
        out.update(step=3, holder=LOCAL, send_to=LOCAL, todo="修改稿已保存，让 Codex 终审",
                   message="%s 对 %s 的修改稿已保存。请终审，不再退回：默认按它的第二版做；它讲出道理的地方不要再坚持，"
                           "值不值得做不归你判断。只有碰硬线、事实错误、结果无法解释或明显超出时间预算的分歧才交我拍板，最多 3 条，"
                           "用大白话问我，每个问题写清两边的说法和各自的代价，让我能原样转给执笔方听听意见。"
                           "没有分歧就起草方案送审，让我在看板上读懂后批准。" % (author, cid))
        if c.get("issues"):
            out["message"] += "\n终审时逐条核对这些提示，不自动再退回。\n" + "\n".join(c["issues"])
    else:
        opened = _open_decisions(project, c)
        stage = disp.get("stage")
        if opened:
            out.update(step=4, holder="研究员", decisions=opened, ask_author=_ask_author(project, c, opened),
                       todo="到看板「待我处理」拍板 %s：%s和 Codex 的说法并排，选一个。拿不准可以先问问 %s" %
                            ("、".join(opened), author, author))
        elif stage in ("awaiting_plan", "changes_requested") or (disp.get("mode") == "mainline"):
            out.update(step=4, holder=LOCAL, send_to=LOCAL, todo="对 Codex 说一句，让它把终审后的方案整理送审",
                       message="%s 已终审。请用 rh consult draft %s 起草方案，保留%s的原话，补齐技术细节和取证后用 rh task plan 送审，"
                               "同步后附上拍板前给 Gemini 的讲解和复核提示词，等我决定。" % (cid, cid, author))
        elif stage == "plan_ready":
            out.update(step=5, holder="研究员", todo="在 %s 待审方案上方复制给 Gemini 讲解并复核，"
                       "有意见先交给 GPT 评估，再勾选决定要跑的实验" % c["task"])
        elif stage == "approved" and task.get("status") not in ("review", "done"):
            out.update(step=6, holder=LOCAL, send_to=LOCAL, todo="Codex 按批准的实验执行，跑完自动入库并生成收获提示词", message=EXECUTE % (c["task"], c["task"]))
        else:
            out.update(step=6, holder="", todo="本轮已结束。需要复盘时说“收获 %s”" % c["task"])
    if out["send_to"] == LOCAL:
        compute = consult.compute_note(project)
        reviewing = out["step"] in (1, 3) and c.get("rules", 1) >= 3
        issued = handoff.upper_bound(c.get("round_hours") or handoff.ROUND_HOURS)
        current = handoff.upper_bound(consult.round_hours(project)) if compute else issued
        if reviewing:
            out["message"] += "\n" + (handoff.round_limit(issued) if issued == current else
                                      "原包按 %s 核验回贴。" % issued)
            out["message"] += "核对并行排队估时，也检查节省开销后对照能否回答原问题。研究是否继续由我决定，不擅自叫停。"
        if compute:
            if not reviewing or issued != current:
                out["message"] += "\n按当前课题的并行排期，整轮不超过 %s。" % current
            out["message"] += "\n" + compute
    return out


# After a run the local assistant records; the author reads. Interpretation is not its job here.
EXECUTE = ("按 %s 已批准的实验执行，逐项登记、运行。入库只记事实：用了哪些数据和划分、生效配置、种子、代码版本、"
           "数值和区间，以及和跑前判据逐条对照的结果（达到、没达到、分不清），运行失败或偏离方案的地方照实写。"
           "不推断原因、不下“说明了什么”的结论、不提下一步，这些留给执笔方小结。"
           "全部结束后推送仓库，直接生成收获提示词（rh consult build %s --results），把要转发的原话交给我。")


def _ask_author(project: Path, c: Dict[str, Any], dids: List[str]) -> str:
    """The open questions as a message the researcher can paste to the author when unsure."""
    L = ["# 研究员想先听听你的看法（%s · 待拍板的 %d 个问题）" % (c["id"], len(dids)), "",
         "这是关于你交的修改稿的待定问题。本地助手（Codex，另一个 AI）和你看法不同，研究员拿不准，想先听你怎么看再拍板。"
         "如果你看不到之前的对话，下面已写全两边的说法。请逐条回答：你倾向哪个选项、理由和依据、选错的代价。"
         "可以改变主意，也可以坚持，不必迎合任何一方。只回答这些问题，不用重写方案，也不用贴检索记录。",
         handoff.REVIEW_REMINDER, ""]
    for k, did in enumerate(dids, 1):
        try:
            d = records.load(project, did)[0]
        except RHError:
            continue
        L += ["## %d. %s（%s）" % (k, d.get("title") or did, did), "", "问题：" + (d.get("question") or "")]
        L += ["- %s：%s" % (v.get("who") or "", v.get("text") or "") for v in d.get("views") or []]
        if d.get("options"):
            L.append("- 可选：" + "；".join(d["options"]))
        L.append("")
    return "\n".join(L).strip()


def _lint(project: Path, c: Dict[str, Any], out: Dict[str, Any]) -> None:
    """Hand-written prompts and letters are checked against the same rules as generated ones."""
    if c["status"] not in ("built", "returned"):
        return
    name = "PROMPT.md" if c["status"] == "built" else _last(project, c, "RETURN")
    path = consult.find(project, c["id"]) / name
    if path.is_file():
        missing = handoff.lint(path.read_text(encoding="utf-8"), handoff.kind_of(name, c.get("mode") or "plan"))
        if missing:
            out["lint"] = missing
            out["lint_fix"] = ("让 Codex 运行 rh consult letter %s 按现行格式重写这封信" % c["id"] if c["status"] == "returned"
                               else "让 Codex 对照 rh relay rules 补齐提示词")


def _last(project: Path, c: Dict[str, Any], prefix: str) -> str:
    pd = consult.find(project, c["id"])
    files = sorted(pd.glob(prefix + "-*.md"), key=lambda p: int(p.stem.split("-")[1]))
    return files[-1].name if files else "PROMPT.md"


def all_batons(project: Path, rows: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Dict[str, Any]]:
    rows = consult.list_consults(project) if rows is None else rows
    out = {}
    for c in rows:
        try:
            out[c["id"]] = baton(project, c["id"], rows)
        except (RHError, OSError):
            continue
    return out


def active(project: Path, rows: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    return [b for b in all_batons(project, rows).values() if b.get("holder")]


def for_copy(project: Path, rid: str, version: str = "") -> Dict[str, Any]:
    """Expand the long briefing only on request. It never opens another author reply slot."""
    if rid.startswith("T"):
        return briefing.build(project, rid, version)
    b = baton(project, rid)
    if b["mode"] == "plan" and b["step"] == 5:
        b.update(briefing.build(project, b["task"], version))
    return b


def render(b: Dict[str, Any], full: bool = True) -> str:
    if b.get("briefing") and "steps" not in b:
        return b["message"]
    steps = " → ".join(("【%s】" % s) if i == b.get("step") else s for i, s in enumerate(b["steps"]))
    L = ["%s　%s　执笔：%s" % (b["id"], "收获与小结" if b["mode"] == "results" else "出方案", b["author"]), "  " + steps,
         "  现在：" + b["todo"]]
    if b.get("lint"):
        L.append("  ⚠ 这份消息可能缺：%s。%s" % ("；".join(b["lint"]), b.get("lint_fix") or ""))
    if b.get("how") and b.get("message"):
        L.append("  怎么发：" + b["how"])
    if b.get("send_to") and b.get("message"):
        if full:
            L += ["", "──── 复制下面这段，发给 %s ────" % b["send_to"], b["message"], "──── 到此为止 ────"]
            if b.get("short"):
                label = ("原对话还开着、仓库也没更新时，可以只发这段" if b.get("issues") else
                         "新对话里已经导入了最新仓库时，也可以只发这句")
                L += ["", "（%s）" % label, b["short"]]
        else:
            L.append("  要转发的完整内容：rh relay %s" % b["id"])
    if b.get("ask_author"):
        if full:
            L += ["", "──── 拿不准时，复制下面这段问 %s（原对话或新对话都行），再把它的回答和你的想法告诉 Codex ────" % b["author"],
                  b["ask_author"], "──── 到此为止 ────"]
        else:
            L.append("  拿不准时问 %s 的原话：rh relay %s" % (b["author"], b["id"]))
    if b.get("then"):
        L += ["", "拿到回复后，对 Codex 说：", b["then"]]
    if not b.get("briefing") and b.get("send_to") == b["author"] and full:
        others = [k for k in consult.CHANNELS if k != b["channel"]]
        L += ["", "想换人执笔（例如 Agy 额度用完）：rh relay %s --to %s" % (b["id"], "|".join(others))]
    return "\n".join(L)


class _Parser(argparse.ArgumentParser):
    """rh relay [ID] [--to …] [--json] | rh relay author gemini|claude|agy"""

    def parse_args(self, args=None, namespace=None):  # type: ignore[override]
        args = list(args or [])
        if args[:1] == ["rules"]:
            return argparse.Namespace(action="rules", rest=args[1:])
        if args[:1] == ["budget"]:
            a = argparse.ArgumentParser(prog="rh relay budget",
                                        description="查看或设置本课题整轮并行后的预计用时上限。能提前结束，不限实验个数。")
            a.add_argument("hours", nargs="*", help="例如 90 分钟、2 小时。省略时显示当前上限")
            ns = a.parse_args(args[1:])
            ns.action = "budget"
            return ns
        if args[:1] == ["author"]:
            a = argparse.ArgumentParser(prog="rh relay author",
                                        description="默认执笔方：gemini（网页版，默认）、claude（云端）或 agy（本机，额度有限）")
            a.add_argument("channel", choices=sorted(consult.CHANNELS))
            ns = a.parse_args(args[1:])
            ns.action = "author"
            return ns
        ns = super().parse_args(args, namespace)
        ns.action = "show"
        return ns


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="rh relay", description="接力进度：现在轮到谁、研究员要转发的原话。"
                "设定默认执笔方：rh relay author gemini|claude|agy；一轮用时上限：rh relay budget 90 分钟；"
                "给执笔方手写消息前看 rh relay rules")
    p.add_argument("id", nargs="?", default="", help="C003 看接力，T003 复制待审方案的 Gemini 讲解提示词。不写列出进行中的接力")
    p.add_argument("--to", choices=sorted(consult.CHANNELS), help="把这个包改交给另一位执笔方（只在等执笔方时可用）")
    p.add_argument("--json", action="store_true")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(list(argv or []))
    if args.action == "rules":
        project = find_project(required=False)
        return handoff.main(args.rest, consult.round_hours(project) if project else handoff.ROUND_HOURS,
                            consult.compute_note(project) if project else "")
    project = find_project()
    if args.action == "budget":
        hours = consult.set_round_hours(project, " ".join(args.hours)) if args.hours else consult.round_hours(project)
        print("每轮并行后的预计总时长不超过 %s，不设下限，不凑时长，实验个数不限。" % handoff.upper_bound(hours))
        compute = consult.compute_note(project)
        if compute:
            print(compute)
        if args.hours:
            print("只对新生成的接力包生效，已发出的提示词不变。")
        return 0
    if args.action == "author":
        consult.set_default_channel(project, args.channel)
        print("以后默认由 %s 执笔。单次可用 rh consult build T… --to gemini|claude|agy 改，"
              "已发出的包用 rh relay C… --to … 换人。" % consult.CHANNELS[args.channel])
        return 0
    if args.to and not args.id:
        raise RHError("--to 要跟接力包编号，例如 rh relay C003 --to gemini；改默认执笔方用 rh relay author")
    if args.id:
        if args.to:
            if args.id.startswith("T"):
                raise RHError("讲解不会换执笔方。换人请使用接力包编号")
            consult.reroute(project, args.id, args.to)
        b = for_copy(project, args.id)
        print(json.dumps(b, ensure_ascii=False, indent=2) if args.json else render(b))
        return 0
    rows = active(project)
    if args.json:
        print(json.dumps({"author": consult.default_channel(project), "active": rows}, ensure_ascii=False, indent=2))
        return 0
    print("默认执笔：%s" % consult.CHANNELS[consult.default_channel(project)])
    reminder = hub.stale(project)
    if reminder:
        print("⚠ " + reminder)
    print("\n\n".join(render(b, full=False) for b in rows) or "没有进行中的接力。研究员说“设计一轮”或“收获 T…”时开始。")
    return 0
