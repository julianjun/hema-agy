"""What every message to an author carries, whoever writes it.

A web author starts each message in a brand-new conversation. Gemini on the web imports the public
repository once per conversation, and that copy goes stale as soon as the server pushes, which it
does at every relay step. So nothing said earlier can be assumed. Web authors also tend to answer
from memory, to bury the plan under search logs, to know nothing about the local data, and to give
way to whoever sounds most certain.

The tools write these rules into every prompt, follow-up and return letter they generate.
`rh relay rules` prints them for anything the local assistant writes by hand, and
`rh relay rules --check FILE` lists what a hand-written message still lacks.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .util import RHError

MIN_SEARCHES = 10

# Five lanes, because a plan built from papers alone is designed blind: how others ran the same
# comparison, what the public data really contain and what the official code really reads out
# decide whether an experiment can be interpreted at all.
LANES: List[Tuple[str, str]] = [
    ("文献", "本领域和相邻领域的原文（顶会、顶刊、大厂技术报告）。顺着关键论文查它引用了谁、后来谁引用了它，专门找相反的结论"),
    ("做法", "别人做过的同类实验具体怎么设计：对照怎么设、数据怎么划分、用什么指标、做了哪些消融、样本多大"),
    ("数据", "公开数据集和数据事实：规模、标注到什么单位（整图、单个对象、病人）、许可、已知的重复和泄漏、"
             "与被测模型的预训练数据是否重叠"),
    ("代码", "官方实现、评测脚本和默认配置：实际读出的是什么、和论文写的对不对得上、有没有现成工具可以直接复用"),
    ("跨领域", "完全不同领域处理同类问题的办法（例如统计学、神经科学、信号处理、遥感、语音），并说明类比在哪里会失效"),
]
# How a search row is recognised as belonging to a lane. Hand-written prompts name lanes their own
# way, so the words are broad; a missing lane is only a reminder, never a refusal.
LANE_HINTS: Dict[str, Tuple[str, ...]] = {
    "文献": ("文献", "论文", "原文", "通用", "原始工作", "综述", "引用", "被引", "paper", "arxiv", "openreview",
             "proceedings", "literature"),
    "做法": ("做法", "怎么做", "实验设计", "对照", "同条件", "消融", "协议", "先例", "protocol", "ablation", "baseline",
             "benchmark", "linear probe", "evaluation"),
    "数据": ("数据", "dataset", "data", "zenodo", "kaggle", "figshare", "mendeley", "huggingface.co/datasets"),
    "代码": ("代码", "实现", "仓库", "源码", "github", "gitlab", "code", "repo", "implementation"),
    "跨领域": ("跨领域", "跨域", "邻近", "相邻", "其他领域", "不同领域", "cross-domain", "cross domain"),
}

# A round is sized by wall-clock time, not by a count: cheap experiments that may teach us something
# are always worth adding, and a round that runs for a day slows the whole loop down.
ROUND_HOURS = "3 小时"

# Researchers lost rounds to plans that took a paper's numbers as settled. Even top venues publish
# leaked splits, lucky seeds and the odd fabrication. Ideas and methods travel; results are claims
# until we have run them ourselves, under a configuration we can name.
EVIDENCE = [
    "**别人的结果只是参考，我们自己跑出来的才是证据。** 顶会、顶刊、大厂的论文也可能划分泄漏、挑了种子、写错数字，"
    "甚至造假；workshop、一般 SCI 期刊和预印本更要小心。",
    "- **从文献里拿什么**：想法、方法设计、动机、作者发现了什么现象、为什么去做、他们自己承认的局限，都可以大胆借。"
    "具体数值（高了几个点、谁比谁强、某种做法“已被证明”无效）只当大致参考，不当已知事实。",
    "- **可信度粗分**：有公开代码、配置和可复现输出，且出自大厂或顶会 oral、spotlight、获奖论文的，相对可信；"
    "普通顶会正文次之；workshop、一般期刊、预印本和博客最弱。哪一档都可能错，差一两个点更说明不了什么。",
    "- **能自己试就自己试**：方案依赖的外部说法，只要能用一个小实验在本轮时间内验证，就把它设计成本轮的实验去测，"
    "不要引用它当结论，更不能拿它当“不用做”的理由。只有复现需要大量算力或时间时，才引用它的数值，并写明“文献报告，未经本地验证”。",
    "- **本地结果也要连着做法读**：引用往轮实验时写实验编号，并说清当时用的数据、划分、配置、种子和读出方式。"
    "不同配置下的数字不能直接相减或排高下。本地结果和文献对不上时，先查两边设置差在哪，对不上本身可能就是线索。",
]

EXTERNAL = "依赖的外部结果"
TIME = "时间预算"


def external_table() -> List[str]:
    return ["| 外部说法（谁、在什么条件下、报告了什么） | 出处与可信度 | 我们自己测过吗（实验编号） | 本轮怎么处理 |",
            "| --- | --- | --- | --- |"]


EXTERNAL_HOW = ("把方案依赖的每条外部数值或结论列成一行。“本轮怎么处理”写“E3 直接验证”、“只借想法，不依赖它的数值”，"
                "或“只作参考：复现需要多少算力或时间”。方案不依赖任何外部结果时写一句“无”。")


def upper_bound(hours: str) -> str:
    """Keep earlier range settings usable without suggesting a minimum."""
    return re.sub(r"^\s*(?:\d+(?:\.\d+)?|[一两二三四五六七八九十半]+)\s*(?:个?小时|分钟|天|h|min)?"
                  r"\s*[-–—~～至到]\s*(?=\d|[一两二三四五六七八九十半])", "", hours.strip(), flags=re.I)


def round_limit(hours: str) -> str:
    return "本轮预计总时长不超过 %s，不设下限。能提前完成就提前结束，不凑时长。" % upper_bound(hours)


def round_rule(hours: str = ROUND_HOURS) -> str:
    return ("**实验个数不设上限。** " + round_limit(hours) +
            "按现有算力从第一项开始算到最后一项结束，并行重叠的时间只算一次。"
            "每个实验的“代价”写预计时长，最后在“%s”里写并行安排和本轮合计。"
            "探索时先看结果能否区分几种解释。同样能回答问题时选省时的做法。"
            "如果没有差异，能排除什么？别为了留出大段余量而删掉关键对照、样本覆盖或必要重复。"
            "预计超出上限时先优化排队、去掉重复计算，仍超时再收窄问题，保留完整对照。"
            "其余想法写进“痛点与方向”并说明需要多少资源。" % TIME)


TIME_FORMAT = ("写各项预计时长、估算依据和并行排队安排。优先参考同条件实测，缺依据时注明，避免逐项和整轮重复加余量。计入排队与收尾，重叠只算一次。"
               "最后单列“本轮合计 X 分钟”，填从首项启动到末项完成的预计用时。")
REVIEW_REMINDER = ("文献结果只作参考，不能代替本地实测。引用本地数字时核对数据、划分、配置和种子。"
                   "按并行排队后的用时核对整轮上限。检查有没有可省的重复计算，也检查是否因高估耗时而删掉了影响判断的对照或样本。")


FRESH = ("**这是一次全新的对话，请只依据本消息工作。** 你看不到之前的任何聊天，本消息已包含需要的全部背景。"
         "如果你导入了 GitHub 仓库，请确认是刚刚导入的：仓库在每一步都会更新，旧对话里的副本已经过期。"
         "请打开联网检索（能用深度研究就用）。")

PLAN_ONLY = ("**回复只交方案本身。** 检索过程只在“检索记录”表里每次一行，不要贴搜索日志、思考过程或大段网页摘录。"
             "研究员要读的是方案，本地助手会按表格和编号逐条核对。")

FACTS_NOTE = ("这些是服务器上核实过的事实，你在网上查不到。它们不是限制你想法的边界：如果你认为本地数据不够，"
              "或者本地助手对数据过于保守，直接说，并给出可用的公开数据和链接。")

NEGOTIATE = [
    "本地助手（另一个 AI）擅长核对文献和事实，常能抓到引用、年份或数据上的错误；但它也容易过于保守、钻牛角尖，"
    "把理想条件当成硬线，或者没读懂研究员真正想要什么。它不一定对，你也不一定对。",
    "- **逐条讲道理，不要盲从，也不要硬撑。** 不要因为它语气笃定就全盘接受，也不要为了面子逐条反驳。"
    "接受、部分接受、不接受都可以，每条写清理由和依据。",
    "- **它指出的引用或事实问题，先自己重新检索核实。** 确实错了就改正；核实后你是对的，给出原文链接。",
    "- **它对数据或可行性的顾虑，对照本地事实判断。** 真会让实验结果无法解释的才接受；只是不完美的，写明局限照做，"
    "或者提出更合适的公开数据。",
    "- **它只管对错，不替你判断值不值得做。** 它对事实、引用、能否解释、时间预算的意见要认真对待；"
    "它流露的“这个大概没用”之类的悲观判断只作参考，按研究员的需求自己拿主意。",
    "- **文献说法不能当裁判。** 不管是你还是它引用的外部结果，都只是参考。争到“文献说过”时，能用小实验测就改成实验去测。",
    "- **每个实验都过一遍。** 方案里有几个实验就逐个检查几个，不只改被点名的那几条。",
    "- **研究员的原话优先于你们两个的意见。** 不讨好任何一方，包括研究员。",
]


KINDS = {"plan": "出方案", "followup": "补做", "bounce": "退回审稿意见", "harvest": "收获与小结",
         "harvest_return": "收获的事实核对"}

def search_duty(min_searches: int = MIN_SEARCHES) -> List[str]:
    """The search contract every plan prompt carries."""
    rows = ["不看别人怎么做，就不知道该怎么设计。下笔前按下面五路检索，每路至少 2 次实质不同的查询，"
            "合计至少 %d 次。改大小写、翻页、反复打开同一篇都不算新的检索。" % min_searches, ""]
    rows += ["%d. **%s**：%s" % (k, name, text) for k, (name, text) in enumerate(LANES, 1)]
    rows += ["",
             "搜到的做法不一定照搬，但不能不搜、不想就下结论。每个实验都要写“参照做法”：谁做过类似的实验、"
             "怎么做的（链接），我们沿用什么、改了什么、为什么；没找到先例就写查过哪些词。",
             "每条参考给可点开的链接，并标注读到哪一步：[读过原文] / [只看了摘要] / [凭记忆，未核实]。"
             "标题、年份、会议拿不准就照实标注，不要编。无法联网就直说，不要假装检索。"]
    return rows


def search_table() -> List[str]:
    return ["| # | 哪一路 | 实际查询词 | 在哪查 | 找到了什么（链接），或为什么排除 |",
            "| --- | --- | --- | --- | --- |"]


def rules(kind: str = "plan", hours: str = ROUND_HOURS, compute: str = "") -> str:
    """The checklist for a message the local assistant writes by hand."""
    if kind not in KINDS:
        raise RHError("--for 选 %s" % " / ".join(KINDS))
    L = ["# 给执笔方的消息必须带上的东西（%s）" % KINDS[kind], "",
         "执笔方每次都在全新的对话里读你的消息，看不到之前的聊天，网页版导入的仓库副本也可能已过期。"
         "研究员只负责复制粘贴，不会替你补背景或提醒规矩。", "",
         "## 开头", "", FRESH, ""]
    if kind in ("plan", "followup", "bounce"):
        L += ["## 背景（全部写进消息，不要指望它记得）", "",
              "- 研究员的原话，逐字摘录，标明以原话为准。",
              "- 这次要它做什么、主线和本轮的问题、研究员关心的角度。",
              "- 本地数据与资源：数据集规模、分组单位、重复和泄漏、许可、算力和时间预算，研究员口头说过的数据情况照录并注明。"
              "附一句：" + FACTS_NOTE]
    if kind == "followup":
        L += ["- 它上一版的方案（只要方案本身：方向、实验、术语、不确定处和参考清单，不要搜索日志）。",
              "- 缺了什么，逐条列出；要求它交完整的新版本，而不是只补缺口。"]
    if kind == "bounce":
        L += ["- 它第一版的方案（只要方案本身和参考清单，不要搜索日志）。",
              "- 本地助手的审稿：先写值得做的地方，再写分歧、小改和暂缓，每条说清依据，语气中立，标明可能有误。",
              "- 原任务说明全文放在附录备查。", "",
              "## 留出博弈的空间（原样放进消息）", "", *NEGOTIATE]
    if kind in ("plan", "followup", "bounce"):
        L += ["", "## 强制检索（原样放进消息）", "", *search_duty()]
        L += ["", "## 外部结果只作参考（原样放进消息）", "", *EVIDENCE]
        L += ["", "## 一轮的大小（原样放进消息）", "", round_rule(hours), TIME_FORMAT]
        if compute:
            L.append(compute)
        L += ["", "## 回复格式", "", PLAN_ONLY, "",
              "固定标题：检索记录（表格，每次一行，第二列写五路之一）、第一印象、痛点与方向（D1…）、实验建议（E1…）、"
              "%s（表格）、%s、术语小抄、我不确定的地方、给本地助手的提醒%s。每个实验写：一句话、为什么做、大概怎么做（2–5 步）、"
              "看到什么算意外、参照做法、来自哪一路、胆量、代价（含预计时长）、参考。" % (
                  EXTERNAL, TIME, "、回应审稿（逐条：接受 / 部分接受 / 不接受和理由）" if kind == "bounce" else ""),
              "", EXTERNAL_HOW]
        if kind != "plan":
            L.append("请它交完整的新版本：保留的实验按原编号完整重写（没改的也写），撤回的在回应里说明，新增的接着编号。")
    if kind in ("harvest", "harvest_return"):
        L += ["## 背景", "", "- 主线和本轮的原话、为什么选这一轮、本轮全部结果（数字、单位、对照）和每项的做法与限制。",
              "- 解读以本轮实测为准，每个数字连着当时的做法读；文献结果只作背景参考，和本地结果对不上时记成线索，不默认谁错。",
              "- 只返回约定的 JSON。"]
        if kind == "harvest_return":
            L += ["- 它第一次交的 JSON 全文、本地助手认为读错的地方和理由、打算按它的口吻小改的片段。",
                  "- 原样放进：核对后你是对的就保留原文并写理由，不要为了迎合而改。"]
    L += ["", "写完用 `rh relay rules --check 文件 --for %s` 自查。" % kind, ""]
    return "\n".join(L)


_CHECKS: Dict[str, List[Tuple[str, Tuple[str, ...]]]] = {
    "fresh": [("开头说明这是新对话、消息自带全部背景（Gemini 网页版每次都要新开对话）",
               ("全新的对话", "新对话", "新开", "所需背景", "全部背景", "不依赖之前"))],
    "words": [("研究员的原话（逐字）", ("原话",))],
    "facts": [("本地数据与资源（执笔方查不到的事实）", ("本地数据", "本地事实", "服务器上核实", "本地资源", "服务器上的数据"))],
    "format": [("按 E1、E2 编号的实验建议和固定字段", ("E1",)), ("每个实验的“一句话”", ("一句话",))],
    "precedent": [("每个实验的“参照做法”（别人怎么做过）", ("参照做法", "参照", "先例"))],
    "plan_only": [("只交方案本身，不贴搜索日志", ("不要贴搜索日志", "不贴搜索日志", "只交方案", "只交完整方案"))],
    "first_plan": [("执笔方上一版的方案", ("第一版", "上一版", "上一次的方案", "你的方案"))],
    "review": [("本地助手的审稿意见", ("审稿",))],
    "negotiate": [("留出博弈空间：不盲从、不硬撑、不讨好", ("不要盲从", "全盘接受", "讨好", "奉承"))],
    "complete": [("要求交完整的新版本", ("完整",))],
    "json": [("约定的 JSON 回复格式", ("JSON",))],
    "evidence": [("外部结果只作参考：自己跑的才是证据，能用小实验验证就自己测", ("只是参考", "只作参考", "未经本地验证"))],
    "external": [("“%s”表：方案依赖的外部说法、可信度和本轮怎么处理" % EXTERNAL, (EXTERNAL,))],
    "budget": [("整轮总时长只有上限，逐项估时并列出并行后的合计", ("总时长", TIME))],
}
_PLAN_RULES = ["evidence", "external", "budget"]
_NEEDS = {"plan": ["fresh", "words", "facts", "format", "precedent", "plan_only", *_PLAN_RULES],
          "followup": ["fresh", "words", "facts", "first_plan", "format", "precedent", "complete", "plan_only", *_PLAN_RULES],
          "bounce": ["fresh", "words", "facts", "first_plan", "review", "negotiate", "complete", "precedent", "plan_only",
                     *_PLAN_RULES],
          "harvest": ["fresh", "json", "evidence"], "harvest_return": ["fresh", "json", "complete"]}


def lanes_in(text: str) -> List[str]:
    low = (text or "").casefold()
    return [name for name, _ in LANES if any(w.casefold() in low for w in LANE_HINTS[name])]


def lint(text: str, kind: str = "plan") -> List[str]:
    """What a message to an author still lacks. Words are matched loosely: a reminder, not a gate."""
    if kind not in KINDS:
        raise RHError("--for 选 %s" % " / ".join(KINDS))
    missing = []
    if kind in ("followup", "bounce"):
        text = text.split("## 附录：第一次交给你的任务说明全文", 1)[0]
    for key in _NEEDS[kind]:
        for label, words in _CHECKS[key]:
            if not any(w in text for w in words):
                missing.append(label)
    if kind in ("plan", "followup", "bounce"):
        if not re.search(r"(?:每路|各路|五路各|五路分别|每一路)\s*至少\s*(?:[2-9]\d*|1\d+|两|二|三|四|五)\s*次", text):
            missing.append("本次五路检索每路至少 2 次不同查询，合计至少 10 次")
        lacking = [name for name, _ in LANES if not any(w.casefold() in text.casefold() for w in LANE_HINTS[name])]
        if lacking:
            missing.append("强制检索缺少这几路：" + "、".join(lacking))
    return missing


def kind_of(name: str, mode: str) -> str:
    """Which checklist fits a packet file: PROMPT.md, FOLLOWUP-n.md or RETURN-n.md."""
    if mode == "results":
        return "harvest_return" if name.startswith("RETURN") else "harvest"
    return "bounce" if name.startswith("RETURN") else "followup" if name.startswith("FOLLOWUP") else "plan"


def main(argv: Optional[Sequence[str]] = None, hours: str = ROUND_HOURS, compute: str = "") -> int:
    p = argparse.ArgumentParser(prog="rh relay rules",
                                description="给执笔方写提示词、补做、退回或交接文档时必须带上的东西；--check 检查手写的消息")
    p.add_argument("--for", dest="kind", default="plan", choices=list(KINDS))
    p.add_argument("--check", default="", help="检查一份手写消息缺了什么")
    args = p.parse_args(list(argv or []))
    if not args.check:
        print(rules(args.kind, hours, compute))
        return 0
    path = Path(args.check)
    if not path.is_file():
        raise RHError("找不到 %s" % args.check)
    missing = lint(path.read_text(encoding="utf-8"), args.kind)
    if not missing:
        print("%s 已带齐%s需要的内容。" % (args.check, KINDS[args.kind]))
        return 0
    print("%s 还缺：" % args.check)
    print("\n".join("  - " + m for m in missing))
    print("对照 rh relay rules --for %s 补齐后再交给研究员转发。" % args.kind)
    return 1


def plan_digest(items: Dict[str, Dict], refs: Dict[str, str], extras: Dict[str, str], limit: int = 24000) -> str:
    """The author's plan without its search log: what a fresh conversation needs to revise it."""
    def order(kv):
        return (kv[0][0], int(re.sub(r"\D", "", kv[0]) or 0))
    L: List[str] = []
    for title, key in (("痛点与方向", "D"), ("实验建议", "E")):
        rows = [(iid, it) for iid, it in sorted(items.items(), key=order) if iid[0] == key]
        if not rows:
            continue
        L += ["### " + title, ""]
        for iid, it in rows:
            L += ["#### %s %s" % (iid, it.get("title") or iid), (it.get("text") or "").strip(), ""]
    for name in (EXTERNAL, TIME, "术语小抄", "我不确定的地方", "给本地助手的提醒"):
        if (extras.get(name) or "").strip():
            L += ["### " + name, extras[name].strip(), ""]
    text = "\n".join(L).strip()
    if refs:
        cited = set(re.findall(r"\b[PK]\d{1,3}\b", text))
        keep = [(k, v) for k, v in refs.items() if k in cited] or list(refs.items())
        text += "\n\n### 参考清单（从你的原文表格摘出，只列方案里引用到的）\n" + "\n".join("- %s：%s" % kv for kv in keep)
    if len(text) > limit:
        text = text[:limit].rstrip() + "\n…（方案过长，后略；全文见仓库里的回复文件）"
    return text
