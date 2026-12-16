"""Web advisor packets: a model in the browser (by default Gemini) proposes directions and
experiments; the local assistant turns them into a runnable round; the researcher arbitrates.

The advisor cannot see the server. It gets the researcher's own words verbatim, a short
background and the research story, and a work contract that makes it search, cite and be bold.
Its reply is parsed into numbered proposals (D1… directions, E1… experiments). The local
assistant must answer every proposal: adopt, adapt (saying what changed), defer (saying why) or
disagree. A disagreement is never settled silently: it becomes a decision for the researcher.
A round plan bound to a packet must carry every adopted proposal, each run naming its source.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import records
from .util import RHError, atomic_write, file_lock, find_project, next_id, now_iso, read_doc, read_json, rel, slugify, write_json

DEFAULT_ADVISOR = "Gemini 网页版"
MAX_REPLY = 2 * 1024 * 1024
MIN_SEARCHES = 6
STANCES = {"adopt": "采用", "adapt": "小改后采用", "defer": "暂缓", "disagree": "有分歧，交研究员裁决"}
WORDS_BUDGET = 5000
STORY_BUDGET = 6000
FIELDS = {"一句话": "plain", "为什么做": "why", "为什么可能是痛点": "why", "为什么": "why",
          "大概怎么做": "how", "怎么做": "how", "看到什么算意外": "surprise", "什么算意外": "surprise",
          "胆量": "boldness", "参考": "refs"}
SECTIONS = ("检索记录", "第一印象", "痛点与方向", "实验建议", "我不确定的地方", "给本地助手的提醒")
ITEM = re.compile(r"^\s{0,3}(?:#{2,6}\s*|\*\*\s*)([DE])\s?(\d{1,2})(?![\d])\s*(?:\*\*)?\s*[.:：、)）\-—]*\s*(.*?)\s*(?:\*\*)?\s*$")
PLAIN_ITEM = re.compile(r"^([DE])(\d{1,2})\s*[.:：、)）]\s*(.+)$")
FIELD = re.compile(r"^\s*[-*]?\s*\**\s*(%s)\s*\**\s*[:：]\s*\**\s*(.*)$" % "|".join(sorted(FIELDS, key=len, reverse=True)))
SECTION = re.compile(r"^\s{0,3}#{1,4}\s*(?:[一二三四五六七八九十\d]+[.、．]\s*)?(%s)" % "|".join(SECTIONS))
URL = re.compile(r"https?://[^\s)\]>，。、；\"'<]+")


def root(project: Path) -> Path:
    return Path(project) / "research" / "consult"


def find(project: Path, cid: str) -> Path:
    if not isinstance(cid, str) or not re.fullmatch(r"C\d{3,}", cid):
        raise RHError("顾问包编号形如 C001")
    d = root(project)
    for p in sorted(d.iterdir()) if d.is_dir() else []:
        if p.is_dir() and (p.name == cid or p.name.startswith(cid + "-")):
            return p
    raise RHError("找不到顾问包 %s（rh consult list）" % cid)


def _meta(pd: Path) -> Dict[str, Any]:
    meta = read_json(pd / "consult.json")
    if not isinstance(meta, dict) or not meta.get("id"):
        raise RHError("顾问包 %s 记录损坏" % pd.name)
    return meta


# ─── what the advisor gets ────────────────────────────────────────────────

def _line_of(project: Path, task: Dict[str, Any]) -> str:
    from . import outline
    disp = task.get("dispatch") or {}
    if disp.get("mode") == "mainline":
        return task["id"]
    spec = outline._source(task, outline._index(project)) if disp else {}
    return disp.get("root") or spec.get("root") or task["id"]


def _cap(text: str, limit: int) -> str:
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit].rstrip() + "…（后略）"


def human_words(project: Path, task_id: str, extra: str = "") -> List[Dict[str, str]]:
    """The researcher's own words about this line, verbatim, newest last. Never paraphrased."""
    from . import ledger, looks, findings
    task = records.load(project, task_id)[0]
    line = _line_of(project, task)
    tasks = {t["id"]: t for t in records.list_records(project, "task")}
    ids = [line] + [t for t, m in tasks.items() if (m.get("dispatch") or {}).get("root") == line and t != line]
    if task_id not in ids:
        ids.append(task_id)
    out: List[Dict[str, str]] = []
    for tid in ids:
        disp = (tasks.get(tid) or {}).get("dispatch") or {}
        where = "主线" if tid == line else "%s 这一轮" % tid
        if disp.get("prompt"):
            out.append({"where": where + "的原话", "at": (tasks[tid].get("created") or "")[:10], "text": disp["prompt"]})
        for fb in disp.get("feedback") or []:
            out.append({"where": where + "的修改意见", "at": (fb.get("at") or "")[:10], "text": fb.get("text") or ""})
    exps = {e["id"] for e in ledger.list_exps(project) if e.get("task") in ids}
    about = set(ids) | exps
    from .story import own_notes
    for n in reversed(own_notes(project)):
        if set(n.get("about") or []) & about:
            out.append({"where": "笔记", "at": (n.get("created") or "")[:10], "text": n["text"]})
    board = findings.board(project)
    for f in board["findings"] + board["folded"]:
        if set(f.get("exps") or []) & exps:
            for note in f.get("notes") or []:
                out.append({"where": "对发现「%s」的批注" % f["title"], "at": (note.get("at") or "")[:10],
                            "text": note.get("text") or ""})
    for look in looks.list_looks(project):
        a = look.get("answer")
        if look["exp"] in exps and a:
            out.append({"where": "看图「%s」后的判断" % look["ask"], "at": (a.get("at") or "")[:10],
                        "text": looks.CHOICES[a["choice"]] + ("。" + a["text"] if a.get("text") else "")})
    if extra.strip():
        out.append({"where": "这次请顾问时的补充", "at": now_iso()[:10], "text": extra.strip()})
    seen, unique = set(), []
    for row in out:
        key = " ".join(row["text"].split())
        if key and key not in seen:
            seen.add(key)
            unique.append(dict(row, text=_cap(row["text"], 1500)))
    total, kept = 0, []
    for row in reversed(unique):  # keep the newest words when the budget is tight; the first words stay too
        total += len(row["text"])
        if total > WORDS_BUDGET and kept and row is not unique[0]:
            continue
        kept.append(row)
    return list(reversed(kept))


def _story(project: Path, line: str) -> str:
    from . import story
    data = story.line(project, line)
    text = story.render(data, compact=True)
    rounds = list(data["rounds"])
    while len(text) > STORY_BUDGET and len(rounds) > 1:
        old = rounds.pop(0)
        done = sum(len(r["exps"]) for r in old["runs"]) + len(old["other_exps"])
        data["notes"].append({"at": old["date"], "text": "（第 %d 轮已压缩：%s，做了 %d 项实验，详情从略）" %
                              (old["number"], old["prompt"][:80], done)})
        data["rounds"] = rounds
        text = story.render(data, compact=True)
    return _cap(text, STORY_BUDGET)


def _project_facts(project: Path) -> List[str]:
    from . import constraints
    pm = Path(project) / "research" / "project.md"
    meta = read_doc(pm)[0] if pm.is_file() else {}
    facts = []
    for key, label in (("domain", "领域"), ("task", "任务"), ("target_venues", "目标会议"), ("compute", "算力"),
                       ("data_access", "数据"), ("deadline", "时间")):
        value = meta.get(key)
        value = "、".join(str(v) for v in value) if isinstance(value, list) else str(value or "").strip()
        if value and value not in ("待定", "undecided"):
            facts.append("- %s：%s" % (label, value))
    facts += ["- 硬约束：" + c for c in constraints.brief(project, public_only=True)]
    return facts


def _prompt(meta: Dict[str, Any], words: List[Dict[str, str]], facts: List[str], frame: Dict[str, Any],
            story_text: str, ask: str, first_round: bool) -> str:
    advisor = meta["advisor"]
    quoted = []
    for w in words:
        quoted.append("**%s**（%s）" % (w["where"], w["at"] or "日期不详"))
        quoted += ["> " + line if line.strip() else ">" for line in w["text"].splitlines()]
        quoted.append("")
    angles = "\n".join("- %s" % b["question"] for b in frame.get("branches") or [])
    task = ("为这条主线的第一批实验提供方向框架和实验建议。第一批里的实验应从不同角度切入，互不依赖，可以同时开跑。"
            if first_round else
            "为下一批实验提供方向框架和实验建议。请兼顾三路：研究员点名的想法（如有）；顺着往轮结果里值得深挖的线索；"
            "以及往轮没有证据支撑、但一旦成立会很有意思的大胆尝试。不要只盯着上一轮。")
    return "\n".join([
        "# 请你担任这条研究主线的方向顾问（%s · %s）" % (meta["id"], advisor),
        "",
        "你在网页端，看不到我们的服务器、代码和数据。服务器上另有一位 AI 助手（下称“本地助手”），会把你的建议落成能跑的实验；"
        "研究员本人会读你的回复并拍板。你最有价值的地方是：读懂研究员真正想要什么，广泛检索，找到可能的痛点，"
        "提出有洞见、甚至大胆的实验。实现细节和服务器上的核实交给本地助手。",
        "",
        "## 一、研究员的原话（逐字摘录，以这里为准）",
        "",
        *quoted,
        "## 二、本地助手对这次需求的理解（可能有误，和原话冲突时以原话为准）",
        "",
        ask.strip() or "（本地助手这次没有补充理解，请直接从原话出发。）",
        "",
        "## 三、这次请你做什么",
        "",
        task,
        "",
        "研究主线：%s" % (frame.get("goal") or "见原话"),
        "要帮助判断：%s" % (frame.get("decision") or "见原话"),
        "研究员关心的角度（不是全部，欢迎补充）：",
        angles or "- （还没有列出）",
        "",
        "## 四、工作要求（请逐条做到，本地助手会逐条核对）",
        "",
        "1. **先检索再下笔。** 至少做 %d 次不同的检索：本领域、相邻领域，以及完全不同的领域里分析同类问题的办法"
        "（例如统计学、神经科学、信号处理、可解释性研究）。在“检索记录”逐条写查询词和找到了什么。不能只凭记忆。" % MIN_SEARCHES,
        "2. **每条参考都给链接并标注读到了哪一步：** [读过原文] / [只看了摘要] / [凭记忆，未核实]。找不到链接就写“未找到链接”，不要编造标题、作者或数字。",
        "3. **先独立想，再看往轮记录。** 先只根据第一到第三部分写“第一印象”，再读最后的附录补充或修正。不要把注意力全放在最近一轮的结果上，原问题里还没碰过的角度同样重要。",
        "4. **胆子要大，也要有稳妥的。** 至少 1 个“大胆”实验：现在没有证据撑腰，但一旦成立会很有意思，或能揭示别人没注意到的规律（可以借鉴别的领域用可视化、数学分析发现问题的做法）。",
        "5. **写成研究员能看懂的话。** 每个实验说清：一句话做什么、为什么做、大概怎么做、看到什么算意外。术语第一次出现时在括号里用大白话解释。",
        "6. **本批实验互相独立。** 每个实验都能单独跑、单独看结论，不依赖本批其他实验的结果。数量宁少勿滥，3–6 个为宜。",
        "7. **不确定就直说。** 单列在“我不确定的地方”。夸大或编造会被本地助手逐条核对出来。",
        "8. **研究需要合理妥协。** 理想条件（例如更严格的数据划分、更多数据来源）做不到时，照常推进，写清这会让结论弱在哪里；只有许可、隐私、用测试集调参、编造结果这类底线不能碰。",
        "",
        "如果回复里检索不足 %d 次、没有可点开的链接、没有大胆实验，或缺少下面的编号格式，本地助手会请研究员把补做要求再发给你。" % MIN_SEARCHES,
        "",
        "## 五、回复格式（请严格使用这些标题和编号，便于本地助手逐条回应）",
        "",
        "### 检索记录",
        "| # | 查询词 | 在哪查 | 找到了什么（链接） |",
        "| --- | --- | --- | --- |",
        "",
        "### 第一印象（读附录之前）",
        "",
        "### 痛点与方向",
        "#### D1 方向标题",
        "- 一句话：",
        "- 为什么可能是痛点：",
        "- 参考：",
        "",
        "### 实验建议",
        "#### E1 实验标题",
        "- 一句话：",
        "- 为什么做：",
        "- 大概怎么做：",
        "- 看到什么算意外：",
        "- 胆量：稳妥 / 大胆",
        "- 参考：",
        "",
        "### 我不确定的地方",
        "",
        "### 给本地助手的提醒",
        "（容易走偏、需要在服务器上核实、或者你认为不该做的事）",
        "",
        "---",
        "",
        "## 附录：课题背景与往轮记录（写完“第一印象”后再读）",
        "",
        "### 课题基本信息",
        *(facts or ["- （课题信息还没填写）"]),
        "",
        "### 研究脉络",
        "",
        story_text or "（这条主线还没有做过实验。）",
        "",
    ])


def build(project: Path, task_id: str, ask: str = "", advisor: str = "", extra: str = "",
          via: str = "cli") -> Dict[str, Any]:
    from . import outline
    project = Path(project)
    task = records.load(project, task_id)[0]
    disp = task.get("dispatch") or {}
    if not disp.get("is_dispatch") or disp.get("mode") not in ("mainline", "plan_first"):
        raise RHError("顾问包只对研究主线或其中一轮生成")
    if task.get("status") in ("done", "cancelled"):
        raise RHError("%s 已结束，请在主线下新开一轮再请顾问" % task_id)
    if not isinstance(ask, str) or len(ask) > 3000 or not isinstance(extra, str) or len(extra) > 3000:
        raise RHError("补充说明最多 3000 字")
    line = _line_of(project, task)
    line_task = records.load(project, line)[0]
    frame = (line_task.get("dispatch") or {}).get("frame") or {}
    if not frame:
        trees = outline.trees(project, tid=line)
        frame = {"goal": trees[0]["goal"] if trees else task.get("title")}
    words = human_words(project, task_id, extra)
    story_text = _story(project, line)
    first_round = not any(e for e in (_story_runs(project, line)))
    with file_lock(project / ".research" / "locks" / "consult.lock"):
        d = root(project)
        d.mkdir(parents=True, exist_ok=True)
        cid = next_id(d, "C", 3)
        pd = d / ("%s-%s" % (cid, slugify(task.get("title") or task_id, 30)))
        pd.mkdir()
        meta = {"id": cid, "task": task_id, "line": line, "advisor": (advisor or "").strip()[:40] or DEFAULT_ADVISOR,
                "ask": ask.strip(), "extra": extra.strip(), "status": "built", "created": now_iso(),
                "by": "human" if via == "dashboard" else (os.environ.get("RH_AGENT") or "ai"), "via": via,
                "replies": [], "decisions": {}}
        prompt = _prompt(meta, words, _project_facts(project), frame, story_text, ask, first_round)
        atomic_write(pd / "PROMPT.md", prompt)
        write_json(pd / "consult.json", meta)
    records.update(project, task_id, log="生成网页顾问包 %s（%s），等研究员转交" % (cid, meta["advisor"]))
    return dict(meta, dir=rel(pd, project), chars=len(prompt))


def _story_runs(project: Path, line: str) -> List[str]:
    from . import ledger
    tasks = {t["id"] for t in records.list_records(project, "task")
             if (t.get("dispatch") or {}).get("root") == line}
    return [e["id"] for e in ledger.list_exps(project) if e.get("task") in tasks and e.get("status") == "succeeded"]


# ─── what comes back ──────────────────────────────────────────────────────

def parse(text: str) -> Dict[str, Any]:
    items: Dict[str, Dict[str, Any]] = {}
    sections: Dict[str, List[str]] = {}
    current_item: Optional[Dict[str, Any]] = None
    current_field: Optional[str] = None
    section = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        m_sec = SECTION.match(line)
        if m_sec:
            section, current_item, current_field = m_sec.group(1), None, None
            sections.setdefault(section, [])
            continue
        m = ITEM.match(line) or (PLAIN_ITEM.match(line.strip()) if not line.lstrip().startswith(("-", "*", "|")) else None)
        if m:
            iid = m.group(1) + str(int(m.group(2)))
            title = re.sub(r"[*#`]+", "", m.group(3)).strip(" ：:")
            current_item = items[iid] = {"id": iid, "kind": "direction" if iid[0] == "D" else "experiment",
                                         "title": title or iid, "fields": {}, "text": []}
            current_field = None
            continue
        if current_item is not None:
            current_item["text"].append(line)
            mf = FIELD.match(line)
            if mf:
                current_field = FIELDS[mf.group(1)]
                current_item["fields"][current_field] = mf.group(2).strip()
            elif current_field and line.strip() and not line.lstrip().startswith("#"):
                current_item["fields"][current_field] = (current_item["fields"][current_field] + " " + line.strip()).strip()
        elif section:
            sections[section].append(line)
    searches = 0
    for line in sections.get("检索记录", []):
        s = line.strip()
        if s.startswith("|") and not re.match(r"^\|[\s:|-]+\|?$", s) and "查询词" not in s:
            searches += 1
        elif re.match(r"^(?:[-*]|\d+[.、])\s+\S", s):
            searches += 1
    for item in items.values():
        item["text"] = "\n".join(item["text"]).strip()
        item["fields"] = {k: re.sub(r"\*\*", "", v).strip() for k, v in item["fields"].items()}
        item["bold"] = "大胆" in item["fields"].get("boldness", "")
    return {"items": items, "sections": {k: "\n".join(v).strip() for k, v in sections.items()},
            "searches": searches, "urls": sorted(set(URL.findall(text))),
            "read": text.count("[读过原文]"), "abstract": text.count("[只看了摘要]"), "memory": text.count("[凭记忆")}


def merged(pd: Path) -> Dict[str, Any]:
    """Every reply counts. A follow-up may only add or refine numbered items."""
    meta = _meta(pd)
    result: Dict[str, Any] = {"items": {}, "sections": {}, "searches": 0, "urls": [], "read": 0, "abstract": 0, "memory": 0}
    urls = set()
    for name in meta.get("replies") or []:
        f = pd / "replies" / name
        if not f.is_file():
            continue
        part = parse(f.read_text(encoding="utf-8"))
        for iid, item in part["items"].items():
            old = result["items"].get(iid)
            if not old:
                result["items"][iid] = item
                continue
            old["fields"].update({k: v for k, v in item["fields"].items() if v})
            old["title"] = item["title"] if item["title"] != iid else old["title"]
            old["text"] = (old["text"] + "\n\n" + item["text"]).strip()
            old["bold"] = "大胆" in old["fields"].get("boldness", "")
        result["sections"].update({k: v for k, v in part["sections"].items() if v})
        for key in ("searches", "read", "abstract", "memory"):
            result[key] += part[key]
        urls.update(part["urls"])
    result["urls"] = sorted(urls)
    return result


def quality(parsed: Dict[str, Any]) -> List[str]:
    issues = []
    exps = [i for i in parsed["items"].values() if i["kind"] == "experiment"]
    if parsed["searches"] < MIN_SEARCHES:
        issues.append("检索记录只有 %d 条，要求至少 %d 次不同的检索，并包括完全不同领域的办法" % (parsed["searches"], MIN_SEARCHES))
    if not parsed["urls"]:
        issues.append("没有任何可点开的参考链接")
    if not exps:
        issues.append("没有按 E1、E2 编号给出实验建议")
    elif not any(i["bold"] for i in exps):
        issues.append("没有标为“大胆”的实验")
    for i in exps:
        missing = [label for key, label in (("plain", "一句话"), ("how", "大概怎么做"), ("surprise", "看到什么算意外"))
                   if not i["fields"].get(key)]
        if missing:
            issues.append("%s 缺少：%s" % (i["id"], "、".join(missing)))
    if not parsed["sections"].get("第一印象"):
        issues.append("缺少“第一印象”：先独立想，再看往轮记录")
    if parsed["memory"] >= 3 and parsed["memory"] > parsed["read"] + parsed["abstract"]:
        issues.append("多数参考标为凭记忆、未核实，请去检索并给出能打开的原文链接")
    return issues


def save_reply(project: Path, cid: str, text: str, via: str = "cli") -> Dict[str, Any]:
    if not isinstance(text, str) or not text.strip():
        raise RHError("回复是空的")
    if len(text.encode("utf-8")) > MAX_REPLY:
        raise RHError("回复太大（> 2 MiB）")
    pd = find(project, cid)
    with file_lock(Path(project) / ".research" / "locks" / "consult.lock"):
        meta = _meta(pd)
        (pd / "replies").mkdir(exist_ok=True)
        name = "%d.md" % (len(meta.get("replies") or []) + 1)
        atomic_write(pd / "replies" / name, text if text.endswith("\n") else text + "\n")
        meta.setdefault("replies", []).append(name)
        if meta.get("status") == "reviewed":
            meta["stale_review"] = True  # a new reply needs a new item-by-item answer
        meta.update(status="replied", replied=now_iso(), reply_via=via)
        write_json(pd / "consult.json", meta)
    parsed = merged(pd)
    return dict(meta, n_items=len(parsed["items"]), issues=quality(parsed))


def followup(project: Path, cid: str) -> str:
    pd = find(project, cid)
    meta = _meta(pd)
    if not meta.get("replies"):
        raise RHError("%s 还没有回复" % cid)
    issues = quality(merged(pd))
    if not issues:
        raise RHError("%s 的回复已满足检索、链接、编号和胆量要求，不需要补做" % cid)
    text = "\n".join(["你上一次的回复还差这些。请只补这些部分，原有编号保持不变，新增的接着往后编号，格式与之前相同：", ""] +
                     ["%d. %s" % (k, x) for k, x in enumerate(issues, 1)] +
                     ["", "仍然要求：先检索再下笔，每条参考给链接并标注 [读过原文] / [只看了摘要] / [凭记忆，未核实]，"
                      "不确定就直说，不要编造。"])
    n = len(list(pd.glob("FOLLOWUP-*.md"))) + 1
    atomic_write(pd / ("FOLLOWUP-%d.md" % n), text + "\n")
    return text


# ─── the local assistant's item-by-item answer ────────────────────────────

def _options(advisor: str) -> List[str]:
    return ["按顾问（%s）的原建议做" % advisor, "按本地助手修改后的做", "两种都做，各算一项实验", "这条先不做"]


def review(project: Path, cid: str, filename: str) -> Dict[str, Any]:
    from .planning import _json
    project = Path(project)
    pd = find(project, cid)
    data = _json(project, filename)
    with file_lock(project / ".research" / "locks" / "consult.lock"):
        meta = _meta(pd)
        if not meta.get("replies"):
            raise RHError("%s 还没有顾问回复，先请研究员转交并保存回复" % cid)
        parsed = merged(pd)
        if data.get("consult") != cid or set(data) - {"consult", "items", "checks", "summary"}:
            raise RHError("回应文件写 consult、items、summary，可选 checks")
        summary = data.get("summary")
        if not isinstance(summary, str) or not 10 <= len(summary.strip()) <= 1200:
            raise RHError("summary 用 10–1200 字说明整体看法：哪里认同，哪里有保留")
        rows = data.get("items")
        if not isinstance(rows, list):
            raise RHError("items 逐条回应顾问的每一个编号")
        expected = set(parsed["items"])
        if not expected:
            raise RHError("顾问回复里没有 D1、E1 这样的编号，先请研究员发补做要求（rh consult followup %s）" % cid)
        old = read_json(pd / "review.json", {}) or {}
        old_stance = {r["id"]: r["stance"] for r in old.get("items", [])}
        clean, seen = [], set()
        for row in rows:
            if not isinstance(row, dict) or row.get("id") not in expected or row["id"] in seen:
                raise RHError("每条回应写顾问回复里的编号，且只写一次")
            seen.add(row["id"])
            stance = row.get("stance")
            if stance not in STANCES:
                raise RHError("stance 选 adopt（采用）、adapt（小改后采用）、defer（暂缓）或 disagree（有分歧）")
            need = {"adopt": ("note",), "adapt": ("note", "change"), "defer": ("note",),
                    "disagree": ("advisor_view", "local_view", "question")}[stance]
            allowed = set(need) | {"id", "stance", "note"}
            if set(row) - allowed:
                raise RHError("%s 的回应只写 %s" % (row["id"], "、".join(sorted(allowed))))
            item = {"id": row["id"], "stance": stance, "title": parsed["items"][row["id"]]["title"]}
            for key in need + (("note",) if "note" in row else ()):
                value = row.get(key)
                if not isinstance(value, str) or not value.strip() or len(value) > 800:
                    raise RHError("%s 的 %s 要写清楚（不超过 800 字）" % (row["id"], key))
                item[key] = " ".join(value.split())
            decision = meta["decisions"].get(row["id"])
            if decision and _decision(project, decision)["status"] == "open" and stance != "disagree":
                raise RHError("%s 已交研究员裁决（%s），等研究员拍板后再改" % (row["id"], decision))
            if old_stance.get(row["id"]) == "disagree" and decision and stance != "disagree":
                item["after_decision"] = decision
            clean.append(item)
        missing = sorted(expected - seen, key=lambda x: (x[0], int(x[1:])))
        if missing:
            raise RHError("还有顾问建议没有回应：%s。每条都要表态，不能悄悄跳过" % "、".join(missing))
        checks = data.get("checks") or []
        if not isinstance(checks, list) or not all(
                isinstance(c, dict) and set(c) <= {"claim", "result", "note", "url"}
                and c.get("result") in ("verified", "not_found", "wrong", "unverified")
                and isinstance(c.get("claim"), str) and c["claim"].strip() for c in checks):
            raise RHError("checks 每条写 claim 和 result（verified / not_found / wrong / unverified），可选 note、url")
        created = []
        for item in clean:
            if item["stance"] != "disagree" or meta["decisions"].get(item["id"]):
                continue
            did = _raise_decision(project, meta, item, parsed["items"][item["id"]])
            meta["decisions"][item["id"]] = did
            created.append(did)
        for item in clean:
            if item["id"] in meta["decisions"]:
                item["decision"] = meta["decisions"][item["id"]]
        result = {"consult": cid, "summary": " ".join(summary.split()), "items": clean, "checks": checks,
                  "at": now_iso(), "by": os.environ.get("RH_AGENT") or "ai"}
        write_json(pd / "review.json", result)
        meta.update(status="reviewed", reviewed=result["at"])
        meta.pop("stale_review", None)
        write_json(pd / "consult.json", meta)
    counts = {k: sum(1 for i in clean if i["stance"] == k) for k in STANCES}
    records.update(project, meta["task"], log="逐条回应网页顾问 %s：%s%s" % (
        cid, "，".join("%s %d" % (STANCES[k], v) for k, v in counts.items() if v),
        "；新增待研究员裁决 " + "、".join(created) if created else ""))
    return dict(result, decisions_created=created)


def _raise_decision(project: Path, meta: Dict[str, Any], item: Dict[str, Any], proposal: Dict[str, Any]) -> str:
    advisor = meta["advisor"]
    body = "\n".join([
        "## 两边的意见", "",
        "### %s的原建议（%s#%s %s）" % (advisor, meta["id"], item["id"], item["title"]), "",
        item["advisor_view"], "", proposal.get("text") or "", "",
        "### 本地助手的看法", "", item["local_view"], "",
        "## 需要你判断", "", item["question"], "",
        "本地助手没有替你决定。你拍板之前，这一条不会进入实验方案。", "", "## 日志", ""])
    did, _ = records.create(project, "decision", "顾问与本地助手的分歧：%s" % item["title"], fields={
        "question": item["question"], "options": _options(advisor), "blocking": False,
        "related": [meta["task"], "%s#%s" % (meta["id"], item["id"])],
        "views": [{"who": advisor, "text": item["advisor_view"]}, {"who": "本地助手", "text": item["local_view"]}],
    }, body=body)
    return did


def _decision(project: Path, did: str) -> Dict[str, Any]:
    try:
        return records.load(project, did)[0]
    except RHError:
        return {"status": "withdrawn"}


# ─── binding a round plan to the advice ───────────────────────────────────

def check_plan(project: Path, task: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
    """Every adopted proposal reaches the plan; nothing deferred or undecided slips in."""
    from .readable import ADVISOR_REF
    runs = [r for b in spec.get("branches", []) for r in b.get("runs", [])]
    refs: Dict[str, List[str]] = {}
    for run in runs:
        if run.get("from_advisor"):
            refs.setdefault(run["from_advisor"], []).append(run["title"])
    consults = {m["id"]: m for m in list_consults(project)}
    bound = [c for c in consults.values() if c["task"] == task["id"]]
    for c in bound:
        if c["status"] == "replied":
            raise RHError("网页顾问 %s 已有回复，先用 rh consult review %s 逐条回应，再提交方案" % (c["id"], c["id"]))
    used = {ADVISOR_REF.fullmatch(ref).group(1) for ref in refs}
    stances: Dict[str, str] = {}
    for cid in sorted(used | {c["id"] for c in bound if c["status"] == "reviewed"}):
        c = consults.get(cid)
        if not c or c["status"] != "reviewed":
            raise RHError("方案引用的顾问包 %s 不存在或尚未逐条回应" % cid)
        for item in c["review"]["items"]:
            ref = "%s#%s" % (cid, item["id"])
            stance = item["stance"]
            if stance == "disagree":
                d = _decision(project, item.get("decision", ""))
                if d.get("status") == "open":
                    if ref in refs:
                        raise RHError("%s 还在等研究员裁决（%s），先不要放进方案" % (ref, item.get("decision")))
                    stances[ref] = "等研究员裁决"
                    continue
                chosen = d.get("decided_option") or ""
                stance = "defer" if d.get("status") != "decided" or chosen == _options(c["advisor"])[3] else "adopt"
                stances[ref] = "研究员裁决：" + (chosen or "已撤回")
            else:
                stances[ref] = STANCES[stance]
            if stance == "defer" and ref in refs:
                raise RHError("%s 在回应里是暂缓或研究员决定不做，方案里却用了" % ref)
            if item["id"].startswith("D"):
                continue  # directions frame the round; they need not map to one run
            if stance in ("adopt", "adapt") and ref not in refs:
                raise RHError("你在 %s 的回应里采纳了 %s「%s」，方案里却没有。把它放进 runs 并写 from_advisor，"
                              "或回到回应改成 defer 并说明理由" % (cid, item["id"], item["title"]))
    for ref in refs:
        if ref not in stances:
            raise RHError("找不到顾问建议 %s，请核对编号" % ref)
    return {"refs": {ref: stances[ref] for ref in refs}, "consults": sorted(used | {c["id"] for c in bound})}


# ─── listing ──────────────────────────────────────────────────────────────

def list_consults(project: Path) -> List[Dict[str, Any]]:
    d = root(project)
    out = []
    for pd in sorted(d.iterdir()) if d.is_dir() else []:
        if not pd.is_dir() or not re.fullmatch(r"C\d{3,}(-.*)?", pd.name):
            continue
        try:
            meta = _meta(pd)
        except RHError:
            continue
        parsed = merged(pd) if meta.get("replies") else None
        meta.update(dir=rel(pd, project), review=read_json(pd / "review.json", None) if meta["status"] == "reviewed" else None,
                    parsed=parsed, issues=quality(parsed) if parsed else [],
                    followups=len(list(pd.glob("FOLLOWUP-*.md"))))
        out.append(meta)
    return out


def state_label(c: Dict[str, Any]) -> str:
    if c["status"] == "built":
        return "提示词已生成，等研究员转交给%s" % c["advisor"]
    if c["status"] == "replied":
        return "已收到回复（%d 条建议），等本地助手逐条回应" % len((c.get("parsed") or {}).get("items") or {})
    items = (c.get("review") or {}).get("items") or []
    counts = [(STANCES[k], sum(1 for i in items if i["stance"] == k)) for k in STANCES]
    return "已逐条回应：" + "，".join("%s %d" % kv for kv in counts if kv[1])


def brief(c: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": c["id"], "advisor": c["advisor"], "status": c["status"], "state": state_label(c),
            "summary": (c.get("review") or {}).get("summary") or ""}


def detail(project: Path, cid: str) -> Dict[str, Any]:
    pd = find(project, cid)
    row = next(c for c in list_consults(project) if c["id"] == _meta(pd)["id"])
    row["prompt"] = (pd / "PROMPT.md").read_text(encoding="utf-8")
    followups = sorted(pd.glob("FOLLOWUP-*.md"), key=lambda p: int(p.stem.split("-")[1]))
    row["followup"] = followups[-1].read_text(encoding="utf-8") if followups else ""
    return row


def render(c: Dict[str, Any]) -> str:
    L = ["%s　%s　%s" % (c["id"], c["advisor"], state_label(c)), "  任务 %s　目录 %s" % (c["task"], c["dir"])]
    for issue in c.get("issues") or []:
        L.append("  ⚠ " + issue)
    review_items = {i["id"]: i for i in ((c.get("review") or {}).get("items") or [])}
    for iid, item in sorted(((c.get("parsed") or {}).get("items") or {}).items(), key=lambda kv: (kv[0][0], int(kv[0][1:]))):
        r = review_items.get(iid)
        L.append("  %s %s%s　%s" % (iid, item["title"], "（大胆）" if item.get("bold") else "",
                                    "→ %s %s" % (STANCES[r["stance"]], r.get("decision") or "") if r else "未回应"))
    return "\n".join(L)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh consult", description="网页顾问（默认 Gemini 网页版）：出方向和实验建议，本地助手逐条回应，分歧交研究员")
    s = p.add_subparsers(dest="action", required=True)
    b = s.add_parser("build", help="为主线或某一轮生成给网页顾问的完整提示词，含研究员原话")
    b.add_argument("task", help="主线或轮次编号，如 T002")
    b.add_argument("--ask", default="", help="本地助手对这次需求的理解，会标明可能有误、以原话为准")
    b.add_argument("--advisor", default="", help="网页端模型名，默认 %s" % DEFAULT_ADVISOR)
    b.add_argument("--json", action="store_true")
    sv = s.add_parser("save", help="保存研究员带回的顾问回复（可多次，补做的回复会合并）")
    sv.add_argument("id")
    sv.add_argument("--file", required=True)
    sh = s.add_parser("show")
    sh.add_argument("id")
    sh.add_argument("--prompt", action="store_true", help="打印完整提示词")
    sh.add_argument("--json", action="store_true")
    fu = s.add_parser("followup", help="回复偷工减料时，生成补做要求交研究员转发")
    fu.add_argument("id")
    rv = s.add_parser("review", help="本地助手逐条回应顾问建议，分歧自动交研究员裁决")
    rv.add_argument("id")
    rv.add_argument("--file", required=True, help="项目内 JSON，格式见 research-copilot/references/advisor.md")
    ls = s.add_parser("list")
    ls.add_argument("--json", action="store_true")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    project = find_project()
    if args.action == "build":
        meta = build(project, args.task, args.ask, args.advisor)
        if args.json:
            print(json.dumps(meta, ensure_ascii=False, indent=2))
        else:
            print("已生成 %s（%d 字）：%s/PROMPT.md" % (meta["id"], meta["chars"], meta["dir"]))
            print("请研究员在看板该轮的「网页顾问」里点“复制提示词”，粘贴到%s；回复带回后在同一处粘贴保存。" % meta["advisor"])
    elif args.action == "save":
        path = Path(args.file)
        if not path.is_file():
            raise RHError("找不到回复文件 %s" % args.file)
        meta = save_reply(project, args.id, path.read_text(encoding="utf-8"))
        print("已保存 %s 的第 %d 份回复，解析到 %d 条编号建议" % (args.id, len(meta["replies"]), meta["n_items"]))
        for issue in meta["issues"]:
            print("  ⚠ " + issue)
        if meta["issues"]:
            print("可用 rh consult followup %s 生成补做要求" % args.id)
    elif args.action == "show":
        row = detail(project, args.id)
        if args.json:
            print(json.dumps(row, ensure_ascii=False, indent=2))
        else:
            print(row["prompt"] if args.prompt else render(row))
    elif args.action == "followup":
        print(followup(project, args.id))
    elif args.action == "review":
        result = review(project, args.id, args.file)
        print("已逐条回应 %s：%d 条" % (args.id, len(result["items"])))
        if result["decisions_created"]:
            print("分歧已交研究员裁决：" + "、".join(result["decisions_created"]))
    else:
        rows = list_consults(project)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            print("\n".join(render(c) for c in rows) or "还没有顾问包")
    return 0
