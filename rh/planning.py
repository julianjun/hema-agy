"""Chat intake and evidence checks for the public task-plan command.

Read only local files. Public queries and the choice of primary sources belong to
the researcher/agent, so no project text or images are sent by the validator.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from urllib.parse import urlsplit

from . import records
from .lit.sources import norm_title, paper_key
from .util import RHError, linked_source, read_json


def chat_dispatch(project, prompt, *, title, budget, owner, related, root=None, mainline=False):
    """Use the board's task/note pair. A repeated message must not create another pair."""
    return records.create_dispatch(project, prompt, title=title, budget_hint=budget, about=related,
                                   assignee=owner, via="chat", by=os.environ.get("RH_AGENT") or "ai",
                                   mode="mainline" if mainline else "plan_first", root=root)


def _text(row, key):
    value = row.get(key) if isinstance(row, dict) else None
    if (not isinstance(value, str) or not value.strip()
            or value.strip().lower() in ("…", "...", "待定", "待核", "未核验", "todo", "tbd", "unverified", "verify_pending")):
        raise RHError("方案取证缺少有效的 %s" % key)
    return value.strip()


def _read(project, name, roots):
    """Keep sources inside the project and never probe hidden state or arbitrary devices."""
    try:
        path = project.resolve() / name
        if not linked_source(project, path):
            path = path.resolve()
        rel = path.relative_to(project.resolve())
        if (not rel.parts or rel.parts[0] not in roots or any(p.startswith(".") for p in rel.parts)
                or not path.is_file() or records.restricted_file(project, path)
                or path.stat().st_size > 16 * 1024 * 1024):
            raise RHError("请提供 %s 下可读的文本或原文片段（最大 16 MiB）" % "、".join(roots))
        data = path.read_bytes()
        return str(rel), data.decode("utf-8"), hashlib.sha256(data).hexdigest()
    except (ValueError, OSError, RuntimeError) as exc:
        raise RHError("无法读取项目内的 UTF-8 取证文件 %s" % name) from exc


def _json(project, name):
    _, text, _ = _read(project, name, ("scratch", "research"))
    try:
        obj = json.loads(text)
    except ValueError as exc:
        raise RHError("取证 JSON 格式错误 %s" % name) from exc
    if not isinstance(obj, dict):
        raise RHError("取证 JSON 应为对象")
    return obj


def _paper_title(project, row):
    """Only a retained verified entry or an actual rh lit verify match counts."""
    key = _text(row, "key")
    if row.get("verification"):
        report = _json(project, _text(row, "verification"))
        if not isinstance(report.get("papers"), list):
            raise RHError("核验结果应来自 rh lit verify --out")
        for result in report["papers"]:
            if not isinstance(result, dict) or result.get("status") != "verified":
                continue
            paper = result.get("matched")
            if (isinstance(paper, dict) and all(isinstance(paper.get(k) or "", str) for k in ("title", "doi", "arxiv_id"))
                    and paper_key(paper) == key):
                return _text(paper, "title")
    else:
        library = read_json(project / "research/lit/library.json", []) or []
        if not isinstance(library, list):
            raise RHError("已保留文献目录格式有误")
        for paper in library:
            if isinstance(paper, dict) and paper.get("key") == key and paper.get("verify") == "verified":
                return _text(paper, "title")
    raise RHError("论文 %s 没有对应的已核验书目。请核对保留库或提供 rh lit verify --out 的结果" % key)


def _url(row):
    url = _text(row, "url")
    try:
        parsed = urlsplit(url)
        valid = (parsed.scheme in ("https", "http") and parsed.hostname and "." in parsed.hostname
                 and "@" not in parsed.netloc and parsed.path.strip("/")
                 and not re.search(r"[\x00-\x20]", url)
                 and not re.search(r"(?i)(?:^|&)(?:token|key|api_key|access_token|signature|x-amz-signature)=", parsed.query))
        if parsed.hostname in ("github.com", "www.github.com") and row.get("kind") == "code":
            valid = valid and len(parsed.path.strip("/").split("/")) > 2
    except ValueError:
        valid = False
    if not valid:
        raise RHError("请提供可定位到原文或具体实现的公开 URL")
    return url


def check_plan(project, task, filename, design, guards, cost):
    """Return a short card rationale and durable audit notes, or fail before any writes."""
    disp = task.get("dispatch") or {}
    if disp.get("mode") == "mainline":
        raise RHError("研究主线用 task frame 定方向。收到设计委托再用 task dispatch --root 开一轮。")
    if disp.get("mode") == "explore_only":
        raise RHError("这是只读摸底，请直接答复并记入任务日志，不提交执行方案")
    if not filename and not disp:
        return "", "", {}  # Ordinary engineering tasks retain their existing interface.
    if not filename:
        raise RHError("派活方案须用 --evidence 提交知识库、论文原文和代码依据。见 research-copilot/references/dispatch.md")
    if not design.strip() or not cost.strip() or not 1 <= len([g for g in guards if g.strip()]) <= 4:
        raise RHError("请写清 --design、--cost 和 1–4 条 --guardrail")
    evidence = _json(project, filename)
    if _text(evidence, "task") != task["id"]:
        raise RHError("取证文件与当前任务编号不符")
    rationale = _text(evidence, "reason")
    review = {k: _text(evidence, k) for k in ("criteria","analysis","challenge")}
    review["sources"] = []
    lines = ["验证问题　" + _text(evidence, "question"), "检索记录　" + _text(evidence, "search"),
             "判定和停止条件　" + _text(evidence, "criteria"),
             "分析办法　" + _text(evidence, "analysis"), "反例与局限　" + _text(evidence, "challenge")]
    if "outline" in evidence:
        from . import consult, outline, readable
        spec = outline.validate(project, task, evidence["outline"], strict=True)
        review["outline"] = spec
        terms = readable.glossary(evidence.get("glossary"))
        if any(b.get("runs") for b in spec["branches"]):
            readable.require_cards(spec, terms, has_history=outline.has_history(project, task, spec))
            review["advisor"] = consult.check_plan(project, task, spec)
            if not review["advisor"]:
                del review["advisor"]
        if terms:
            review["glossary"] = terms
        lines.append("原问题　%s　%s" % (spec.get("root", task["id"]), spec["goal"]))
        lines.extend("  [%s · %s] %s　%s" % (b["key"], outline.SCOPES[b["scope"]], b["question"], b["contrast"])
                     for b in spec["branches"])
    elif (task.get("human_plan") or {}).get("review", {}).get("outline"):
        raise RHError("修订时请保留原问题 outline，写明哪些分支本轮未覆盖")
    if disp:
        from . import outline
        if outline.confirm_batches(project):
            root = (review.get("outline") or {}).get("root")
            review["selection"] = outline.selection(evidence.get("selection"), strict=bool(root))
            if root:
                brief = outline.require_root(project, root)["dispatch"].get("frame")
                if brief:
                    review["frame"] = brief
            outline.check_batch(project, task, review)
            lines.append("全局取舍　" + json.dumps(review["selection"], ensure_ascii=False))
    for branch in review.get("outline", {}).get("branches", []):
        lines.extend("  本批实验 [%s] %s" % (branch["key"], json.dumps(run, ensure_ascii=False))
                     for run in branch.get("runs", []))
    feedback_count = len(disp.get("feedback") or [])
    if type(evidence.get("feedback_count", 0)) is not int or evidence.get("feedback_count", 0) != feedback_count:
        raise RHError("请核对最新修改意见，本版需填写 feedback_count=%d 和 response" % feedback_count)
    if feedback_count:
        review["response"] = _text(evidence, "response")
        lines.append("回应第 %d 条意见　%s" % (feedback_count, review["response"]))
    labels = {"local": "本地知识", "paper": "论文", "code": "实现"}
    sources = evidence.get("sources")
    if not isinstance(sources, list) or not sources:
        raise RHError("请提供 sources 数组，逐项对应技术选择")
    seen = set()
    fingerprints = {}
    for row in sources:
        kind = _text(row, "kind")
        if kind not in labels:
            raise RHError("证据 kind 请选择 local、paper 或 code")
        where, use, quote = (_text(row, k) for k in ("where", "use", "quote"))
        roots = ("research", "configs") if kind == "local" else ("scratch", "baselines")
        name, text, digest = _read(project, _text(row, "file"), roots)
        excerpt = " ".join(quote.split())
        if len(excerpt) < 8 or len(excerpt) > 400 or excerpt not in " ".join(text.split()):
            raise RHError("%s 中找不到对应短摘录（8–400 字符，忽略连续空白）" % name)
        if fingerprints.setdefault(digest, kind) != kind:
            raise RHError("不能用同一份原文充当多类来源")
        source = name if kind == "local" else _url(row)
        if kind == "paper":
            title = _paper_title(project, row)
            if not norm_title(title) or norm_title(title) not in norm_title(text):
                raise RHError("论文原文快照与已核验题名不符，请保留含标题的原文")
            source = "%s (%s) %s" % (title, row["key"], source)
        if kind == "code":
            source += " @ " + _text(row, "version")
        review["sources"].append({"label": title if kind == "paper" else labels[kind], "use": use})
        lines.append("【%s】%s　%s\n  “%s” → %s\n  %s  sha256=%s" %
                     (labels[kind], source, where, excerpt, use, name, digest))
        seen.add(kind)
    missing = [labels[k] for k in labels if k not in seen]
    if missing:
        raise RHError("尚缺%s依据，请补查后再送审" % "、".join(missing))
    punctuation = " " if design.rstrip().endswith(("。", "？", "！", ".")) else "。"
    return punctuation + rationale, "\n" + "\n".join(lines), review
