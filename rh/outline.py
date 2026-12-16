"""Research lines, independent rounds, approved items and live evidence."""
from __future__ import annotations

import hashlib
import os
import re
from collections import defaultdict
from pathlib import Path

from . import collection, ledger, readable, records
from .util import RHError, file_lock, now_iso, read_json, write_json

SCOPES = {"now": "本轮", "conditional": "有条件", "open": "本轮未覆盖"}


def confirm_batches(project):
    path = Path(project) / ".research/project.json"
    settings = read_json(path) if path.exists() else {}
    if not isinstance(settings, dict) or type(settings.get("confirm_batches", False)) is not bool:
        raise RHError("请核对课题的分批审批设置")
    return settings.get("confirm_batches", False)


def frame(project, tid, filename):
    """Separate the enduring research question from all experimental approvals."""
    from .planning import _json, _text
    task = _tasks(records.list_records(project, "task")).get(tid)
    disp = dict(task["dispatch"]) if task else {}
    if disp.get("mode") != "mainline" or disp.get("stage") not in ("awaiting_frame", "changes_requested"):
        raise RHError("请指定待定调或收到修改意见的研究主线")
    data = _json(project, filename)
    if set(data) != {"task", "goal", "decision", "boundary", "angles"} or data.get("task") != tid:
        raise RHError("主线需要 task、goal、decision、boundary、angles，不提前安排实验")
    brief = {k: _text(data, k) for k in ("goal", "decision", "boundary")}
    angles = data["angles"]
    if (not isinstance(angles, list) or not angles or
            not all(isinstance(a, dict) and set(a) == {"key", "question"} for a in angles)):
        raise RHError("angles 只列角度短名 key 和要弄清的 question")
    branches = [dict(a, scope="open", contrast="只记录角度，具体对照留到选中该问题时设计") for a in angles]
    brief["branches"] = _check(dict(goal=brief["goal"], branches=branches))["branches"]
    disp.update(frame=brief, stage="framed")
    records.update(project, tid, fields={"dispatch": disp}, expected_task=task,
                   log="主线定调　%s　%s　%s　%s" % (brief["goal"], brief["decision"], brief["boundary"],
                       "、".join(b["question"] for b in brief["branches"])))


def require_root(project, root):
    tasks = _tasks(records.list_records(project, "task"))
    if not isinstance(root, str) or root not in tasks:
        raise RHError("找不到活动主线")
    task = tasks[root]
    if task["dispatch"].get("root") or _source(task, _index(project)).get("root"):
        raise RHError("请关联最初的主线，不把轮次逐层串接")
    if task["dispatch"].get("mode") == "mainline" and task["dispatch"].get("stage") != "framed":
        raise RHError("先定下主线问题与边界，再开一轮")
    return task


def selection(data, strict=False):
    """strict=True for a new round under a research line: every design lane must be accounted for."""
    from .planning import _text
    if not isinstance(data, dict) or data.get("focus") not in ("breadth", "continue", "deepen"):
        raise RHError("请用 selection 说明本轮取舍，focus 选 breadth、continue 或 deepen")
    if set(data) - {"focus", "alternative", "unfinished", "reason", "lanes"}:
        raise RHError("selection 只写 focus、alternative、unfinished、reason 和 lanes")
    result = {k: _text(data, k) for k in ("focus", "alternative", "unfinished", "reason")}
    lanes = readable.lanes(data.get("lanes"), strict)
    if lanes:
        result["lanes"] = lanes
    return result


def has_history(project, task, spec):
    """Whether earlier rounds of the same line already have reviewed experiments to follow."""
    root = spec.get("root")
    if not root:
        return False
    for tree in trees(project, tid=root):
        for row in tree["rounds"]:
            if row["id"] == task["id"] or int(row["id"][1:]) > int(task["id"][1:]):
                continue
            for b in row["branches"]:
                if any(e["status"] == "succeeded" and e.get("verdict") for e in b["experiments"]):
                    return True
    return False


def _check_prior(project, task, spec, refs):
    if not refs:
        return
    tasks = _tasks(records.list_records(project, "task"))
    index = _index(project)
    for eid in refs:
        meta = ledger.load_meta(project, eid)
        prev = tasks.get(meta.get("task"))
        if (not prev or int(prev["id"][1:]) >= int(task["id"][1:]) or
                (_source(prev, index).get("root") or prev["id"]) != spec.get("root") or
                ledger.infer_category(meta) != "research" or meta.get("status") != "succeeded" or
                not meta.get("conclusion")):
            raise RHError("只能引用同一主线中较早轮次已完成并复盘的活动实验。本轮实验必须能独立运行。")


def check_batch(project, task, review, selected=None):
    spec = review.get("outline")
    current = [b for b in (spec or {}).get("branches", []) if b["scope"] == "now"]
    if not current or any(not b.get("runs") for b in current):
        raise RHError("请在 outline 中列出本批子问题，每个 now 分支用 runs 列出可独立执行的实验")
    choice = selection(review.get("selection"))
    refs = {eid for b in current for r in b["runs"] for eid in r["depends_on"]}
    if choice["focus"] == "deepen" and not refs:
        raise RHError("深挖需在 depends_on 指明值得继续追查的既有活动证据，并说明优于其他角度的理由")
    if spec.get("root"):
        parent = require_root(project, spec["root"])
        if parent["dispatch"].get("mode") == "mainline" and (
                parent["dispatch"]["frame"] != review.get("frame")):
            raise RHError("主线已经修改，请按最新目标重审本轮方案")
    if selected is not None:
        if not isinstance(selected, list):
            raise RHError("请逐项勾选本轮要执行的实验")
        refs = {eid for b in current for r in b["runs"] if r["title"] in selected for eid in r["depends_on"]}
    _check_prior(project, task, spec, refs)


def _claim(project, task, title):
    key = hashlib.sha256((records.review_version(task) + "\n" + title).encode()).hexdigest()
    return Path(project) / ".research/batch-claims" / key


def batch_slot(project, tid, kind, category, title, tags, question, compare_to=None):
    """Bind one readable title to one approved branch. No results are stored in a claim."""
    if not confirm_batches(project) or (kind == "other" and category == "infra"):
        return None
    if category == "infra" or not tid:
        raise RHError("研究实验需要已批准的 --task。准备与自测用 --kind other --category infra。")
    task = records.load(project, tid)[0]
    disp = task.get("dispatch") or {}
    if disp.get("mode") != "plan_first" or disp.get("plan") != task.get("human_plan"):
        raise RHError("研究实验要关联人类确认过本批清单的派活")
    spec = _formal(task)
    if not spec or title not in disp.get("selected", []):
        raise RHError("实验未经逐项确认。请按 rh task tree %s 中获批标题登记，新增实验须另行确认。" % tid)
    branch, run = next((b, r) for b in spec["branches"] for r in b.get("runs", []) if title == r["title"])
    if compare_to and compare_to not in run["depends_on"]:
        raise RHError("--compare-to 只可引用方案已列的往轮活动实验")
    if spec.get("root"):
        parent = require_root(project, spec["root"])
        if parent["dispatch"].get("frame") != task["human_plan"]["review"].get("frame"):
            raise RHError("主线已经修改，请按最新目标重审本轮方案")
    _check_prior(project, task, spec, run["depends_on"])
    label = "branch:" + branch["key"]
    if any(tag.startswith("branch:") and tag != label for tag in tags):
        raise RHError("实验与获批子问题不匹配")
    if label not in tags:
        tags.append(label)
    if question and question.startswith("N") and question != disp.get("note_id"):
        raise RHError("请关联本轮原话或对应的追问")
    return _claim(project, task, title), disp.get("note_id")


def _tasks(rows):
    return {t["id"]: t for t in rows if isinstance(t.get("dispatch"), dict)
            and t["dispatch"].get("is_dispatch") and t["dispatch"].get("mode") in ("plan_first", "mainline")
            and t.get("status") != "cancelled"}


def _path(project):
    return Path(project) / "research/requests.json"


def _index(project):
    path = _path(project)
    if not path.exists():
        return {}
    data = read_json(path)
    if not isinstance(data, dict) or not all(isinstance(v, dict) for v in data.values()):
        raise RHError("请核对 research/requests.json，原始委托与审批保留在各任务内")
    return data


def _formal(task):
    plan = task.get("human_plan") or {}
    return (plan.get("review") or {}).get("outline")


def _source(task, index):
    entry = index.get(task["id"], {})
    frame = task["dispatch"].get("frame")
    if frame:
        return {"goal": frame["goal"], "branches": frame["branches"]}
    return _formal(task) or entry.get("outline") or {}


def _check(spec, strict=False):
    from .planning import _text
    goal = _text(spec, "goal")
    if set(spec) - {"goal", "branches", "root"}:
        raise RHError("outline 只记录 goal、branches 和可选的 root")
    branches = spec.get("branches")
    if not isinstance(branches, list) or not branches:
        raise RHError("请列出原问题下的 branches")
    clean = {}
    titles = set()
    for b in branches:
        key = _text(b, "key")
        if not re.fullmatch("[a-z][a-z0-9-]{0,47}", key) or key in clean:
            raise RHError("分支 key 须为不重复的小写短名，可用短横线")
        if b.get("scope") not in tuple(SCOPES) or set(b) - {"runs"} != {"key", "scope", "question", "contrast"}:
            raise RHError("分支需要 key、question、scope（now/conditional/open）和 contrast（判别办法或缺口）")
        clean[key] = {k: _text(b, k) for k in ("key", "question", "scope", "contrast")}
        if "runs" in b:
            if b["scope"] != "now" or not isinstance(b["runs"], list) or not b["runs"]:
                raise RHError("只有本批 now 分支填写 runs 实验标题列表")
            clean[key]["runs"] = []
            for item in b["runs"]:
                base = {"title", "test", "inputs", "depends_on"}
                if (not isinstance(item, dict) or not base <= set(item)
                        or set(item) - base - set(readable.REQUIRED) - set(readable.OPTIONAL)):
                    raise RHError("每项 runs 写 title、test、inputs、depends_on，以及给研究员看的 plain、why、"
                                  "steps、look_for、lane（可选 cost、from_advisor、changes）。无依赖填空列表。")
                run = {k: _text(item, k) for k in ("title", "test", "inputs")}
                title = run["title"]
                refs = item["depends_on"]
                if not isinstance(refs, list) or not all(isinstance(x, str) and collection.EID.fullmatch(x) for x in refs):
                    raise RHError("depends_on 只接受已完成的往轮实验编号，不能引用同轮计划")
                run["depends_on"] = list(dict.fromkeys(refs))
                run.update(readable.clean_run(item, strict))
                if title in titles or "\n" in title:
                    raise RHError("本批实验标题须为不重复的单行文字")
                clean[key]["runs"].append(run)
                titles.add(title)
    result = {"goal": goal, "branches": list(clean.values())}
    if "root" in spec:
        result["root"] = _text(spec, "root")
    return result


def validate(project, task, spec, strict=False):
    result = _check(spec, strict)
    bound = task["dispatch"].get("root")
    if bound:
        if result.get("root", bound) != bound:
            raise RHError("本轮不能切换到另一条研究主线")
        result["root"] = bound
    root = result.get("root")
    if root:
        tasks = _tasks(records.list_records(project, "task"))
        if (root not in tasks or root not in task.get("related", []) or
                int(root[1:]) >= int(task["id"][1:]) or _source(tasks[root], _index(project)).get("root")):
            raise RHError("root 须指向已关联的更早原始委托，相关任务不会自动合并")
    return result


def register(project, tid, filename):
    """Attach a reading index to an existing plan without editing that task or any EXP."""
    from .planning import _json
    data = _json(project, filename)
    if data.get("task") != tid or set(data) - {"task", "outline", "links"}:
        raise RHError("索引须含当前 task 和 outline 或 links")
    with file_lock(Path(project) / ".research/locks/requests.lock"):
        task = _tasks(records.list_records(project, "task")).get(tid)
        if not task:
            raise RHError("仅可关联活动记录中的研究委托")
        if task["dispatch"].get("mode") == "mainline":
            raise RHError("主线用 task frame 定调，实验归入对应轮次")
        index = _index(project)
        entry = index.setdefault(tid, {"links": {}})
        spec = _source(task, index)
        if "outline" in data:
            if _formal(task):
                raise RHError("已送审的分支由原方案维护，仅可补充 links")
            spec = validate(project, task, data["outline"])
            if entry.get("outline") and entry["outline"] != spec:
                raise RHError("已有原问题索引。追加实验只需 links，修订方案用 task plan")
            entry["outline"] = spec
        links = data.get("links", {})
        if not spec or not isinstance(links, dict) or not (links or "outline" in data):
            raise RHError("缺少原问题分支或有效的 links")
        keys = {b["key"] for b in spec["branches"]}
        live = {e["id"] for e in ledger.list_exps(project)
                if e.get("task") == tid and ledger.infer_category(e) != "infra"}
        for eid, group in links.items():
            if (eid not in live or not isinstance(group, list) or not group
                    or not all(isinstance(k, str) and k in keys for k in group)):
                raise RHError("links 仅可将本任务的活动研究实验指向已有分支")
            entry["links"][eid] = list(dict.fromkeys(group))
        entry.update(updated=now_iso(), by=os.environ.get("RH_AGENT") or "ai")
        write_json(_path(project), index)
    return len(links)


def _brief(project, exp):
    conclusion = exp.get("conclusion") if isinstance(exp.get("conclusion"), dict) else {}
    view = collection.reader_view(project, exp, {"takeaway": (exp.get("human_digest") or {}).get("takeaway")
                                                or conclusion.get("text", "")})
    return {"id": exp["id"], "title": view["display"].get("title") or exp.get("title"),
            "status": exp.get("status"), "verdict": conclusion.get("verdict"),
            "takeaway": view["takeaway"]}


def _state(exps):
    if not exps:
        return "未关联研究实验"
    states = []
    for e in exps:
        if e["status"] == "succeeded":
            label = {"supports": "有支持证据", "refutes": "有反例", "n/a": "未判定",
                     "inconclusive": "结论未定"}.get(e["verdict"], "待复盘")
        else:
            label = {"planned": "已登记", "running": "进行中"}.get(e["status"], "未成功运行")
        if label not in states:
            states.append(label)
    return "、".join(states)


def trees(project, tasks=None, exps=None, tid=None):
    tasks = _tasks(records.list_records(project, "task") if tasks is None else tasks)
    if tid and tid not in tasks:
        raise RHError("找不到该研究委托")
    groups = defaultdict(list)
    for e in ledger.list_exps(project) if exps is None else exps:
        if e.get("task") in tasks:
            groups[e["task"]].append(e)
    index = _index(project)
    outlines = {}
    for key, task in tasks.items():
        source = _source(task, index)
        outlines[key] = _check(source) if source else {}
    forest = {}
    for key, t in sorted(tasks.items(), key=lambda pair: int(pair[0][1:])):
        spec = outlines[key]
        root = t["dispatch"].get("root") or spec.get("root")
        if root not in tasks:
            root = key
        prompt = " ".join((tasks[root]["dispatch"].get("prompt") or tasks[root]["title"]).split())
        tree = forest.setdefault(root, {"root": root, "goal": outlines[root].get("goal") or prompt[:120],
                                       "rounds": []})
        disp = t["dispatch"]
        if disp.get("mode") == "mainline":
            tree["frame"] = dict(disp.get("frame") or {}, prompt=disp.get("prompt"), stage=disp.get("stage"),
                                 feedback=disp.get("feedback", []), note=disp.get("note_id"))
            continue
        plan = t.get("human_plan") or {}
        row = {"id": key, "note": disp.get("note_id"), "prompt": disp.get("prompt"),
               "withdrawn": bool(t.get("_withdrawn")),
               "status": t.get("status"), "stage": disp.get("stage"), "feedback": disp.get("feedback", []),
               "summary": plan.get("summary"), "cost": plan.get("cost"),
               "selection": (plan.get("review") or {}).get("selection"),
               "selected": disp.get("selected"),
               "delivery": t.get("delivery") if t.get("status") in ("review", "done") else None,
               "branches": [], "unassigned": [], "infra": 0}
        tree["rounds"].append(row)
        branches = {b["key"]: dict(b, experiments=[]) for b in spec.get("branches", [])}
        links = index.get(key, {}).get("links", {})
        if not isinstance(links, dict):
            raise RHError("请核对原问题索引中的 links")
        for exp in groups[key]:
            if ledger.infer_category(exp) == "infra":
                row["infra"] += 1
                continue
            tagged = [tag[7:] for tag in exp.get("tags") or [] if str(tag).startswith("branch:")]
            labels = links.get(exp["id"], tagged)
            if not isinstance(labels, list) or not all(isinstance(v, str) for v in labels):
                raise RHError("分支索引格式有误")
            brief = _brief(project, exp)
            if not labels or not set(labels) <= branches.keys():
                row["unassigned"].append(brief)
                continue
            for name in dict.fromkeys(labels):
                branches[name]["experiments"].append(brief)
        for b in branches.values():
            b["state"] = _state(b["experiments"])
            if b.get("runs"):
                registered = {e.get("title") for e in groups[key] if ledger.infer_category(e) != "infra"}
                b["runs"] = [dict(run, registered=run["title"] in registered) for run in b["runs"]
                             if not row["withdrawn"] or run["title"] in registered or
                             (t["status"] in ("approved", "in_progress") and not _claim(project, t, run["title"]).exists())]
            row["branches"].append(b)
        if row["withdrawn"]:
            row["selection"] = None
            if row["selected"]:
                row["selected"] = [r["title"] for b in row["branches"] for r in b.get("runs", [])
                                   if r["title"] in row["selected"]]
    return [tree for tree in forest.values() if not tid or tree["root"] == tid or
            any(r["id"] == tid for r in tree["rounds"])]


def _coverage(tree):
    """Preserve the original order and accumulate evidence across rounds, not just the latest plan."""
    angles = {}
    for b in (tree.get("frame") or {}).get("branches", []):
        angles[b["key"]] = dict(question=b["question"], experiments=[], pending=[], skipped=[])
    for r in tree["rounds"]:
        for b in r["branches"]:
            item = angles.setdefault(b["key"], dict(question=b["question"], experiments=[], pending=[], skipped=[]))
            item["experiments"].extend(b["experiments"])
            for run in b.get("runs", []):
                if r.get("selected") is None or run.get("registered"):
                    continue
                group = "pending" if run["title"] in r["selected"] else "skipped"
                item[group].append(r["id"] + " " + run["title"])
    return angles


def overview(tree):
    """First pass for designing a round. No metric or narrative privileges the last experiment."""
    frame = tree.get("frame") or {}
    angles = []
    for key, a in _coverage(tree).items():
        rows = a["experiments"]
        done = [e for e in rows if e["status"] == "succeeded" and e.get("verdict")]
        angles.append(dict(key=key, question=a["question"], reviewed=len(done),
                           pending=a["pending"] + [e["id"] for e in rows if e not in done],
                           skipped=a["skipped"]))
    return dict(root=tree["root"], goal=tree["goal"], decision=frame.get("decision"), boundary=frame.get("boundary"),
                prompt=frame.get("prompt") or tree["rounds"][0]["prompt"], angles=angles,
                rounds=[dict(id=r["id"], status=r["status"], withdrawn=r["withdrawn"]) for r in tree["rounds"]])


def render_overview(rows):
    lines = []
    for line in rows:
        lines.extend(["# %s　%s" % (line["root"], line["goal"]), "原话　"+(line["prompt"] or "")])
        if line["decision"]:
            lines += ["要判断　" + line["decision"], "范围　" + line["boundary"]]
        for a in line["angles"]:
            lines.append("  %s　%s　已复盘 %d 项" % (a["key"], a["question"], a["reviewed"]))
            if a["pending"]:
                lines.append("    未完成或待核　" + "、".join(a["pending"]))
            if a["skipped"]:
                lines.append("    人类未选，不自动重排　" + "、".join(a["skipped"]))
    return "\n".join(lines) or "当前没有研究主线"


def positions(project, tasks, exps):
    """Give each experiment exactly one place on the board, retaining all links in the tree."""
    positions = {}
    for tree in trees(project, tasks, exps):
        base = {"root": tree["root"], "goal": tree["goal"]}
        for row in tree["rounds"]:
            for branch in row["branches"]:
                for exp in branch["experiments"]:
                    positions.setdefault(exp["id"], dict(base, key=branch["key"], question=branch["question"]))
            for exp in row["unassigned"]:
                positions[exp["id"]] = dict(base, key="", question="待归类")
    return positions


def summary(trees):
    lines = []
    for tree in trees:
        rounds = tree["rounds"]
        if rounds and not tree.get("frame") and all(r.get("withdrawn") and r["status"] in ("review", "done") and not r["unassigned"]
               and not any(b["experiments"] for b in r["branches"]) for r in rounds):
            lines.append("  %s  %s　原问题保留，结果已收起。重新开展须另送审。" % (tree["root"], tree["goal"]))
            continue
        by_key = _coverage(tree)
        gaps, pending, uncertain = [], [], []
        for b in by_key.values():
            exps = b["experiments"]
            if b["pending"]:
                pending.append(b["question"])
            elif not exps and not b["skipped"]:
                gaps.append(b["question"])
            elif not exps:
                continue
            elif any(e["status"] in ("planned", "running") or
                     (e["status"] == "succeeded" and not e["verdict"]) for e in exps):
                pending.append(b["question"])
            elif not any(e["status"] == "succeeded" and e["verdict"] in ("supports", "refutes") for e in exps):
                uncertain.append(b["question"])
        unassigned = sum(len(r["unassigned"]) for r in rounds)
        if rounds and not tree.get("frame") and all(r["status"] == "done" for r in rounds) and not (gaps or pending or uncertain or unassigned):
            continue
        ids = list(dict.fromkeys([tree["root"]] + [r["id"] for r in rounds]))
        lines.append("  %s  %s" % (" → ".join(ids), tree["goal"]))
        if tree.get("frame"):
            lines.append("    主线　" + (tree["frame"].get("decision") or "先定目标和边界，暂不排实验"))
        for label, items in (("尚无关联研究实验", gaps), ("已登记、在跑或待复盘", pending), ("尚无明确判定", uncertain)):
            if items:
                lines.append("    %s　%s" % (label, " · ".join(items[:4])) +
                             (" 等 %d 项" % len(items) if len(items) > 4 else ""))
        if any(not r["branches"] for r in rounds):
            lines.append("    尚未拆分的委托保留原话，设计时区分总问题和本轮能回答的部分。")
        if unassigned:
            lines.append("    %d 项研究实验尚未关联具体分支" % unassigned)
    return lines


def render(trees):
    lines = []
    for tree in trees:
        lines.append("# %s　%s" % (tree["root"], tree["goal"]))
        if tree.get("frame"):
            lines.extend(render_overview([overview(tree)]).splitlines()[1:])
            for f in tree["frame"]["feedback"]:
                lines.append("  主线反馈　" + f["text"])
        for row in tree["rounds"]:
            lines.append("  %s　%s　[%s / %s]" % (row["id"], row["note"], row["status"], row["stage"]))
            lines.append("  原话　" + (row["prompt"] or ""))
            if row.get("withdrawn"):
                lines.append("  有实验已移出活动账本。仅使用下列活动证据，旧交付和日志不作为依据。")
            if row.get("selection") and not row.get("withdrawn"):
                choice = row["selection"]
                lines.extend(["  其他角度　"+choice["alternative"], "  未完成项　"+choice["unfinished"],
                              "  本轮取舍　"+choice["reason"]])
            for f in row["feedback"]:
                lines.append("  反馈　" + f["text"])
            for label, k in (("方案", "summary"), ("预算", "cost"), ("交付", "delivery")):
                if row[k]:
                    lines.append("  %s　%s" % (label, row[k]))
            branches = list(row["branches"])
            if row["unassigned"]:
                branches.append({"key": "?", "question": "未归入分支", "experiments": row["unassigned"]})
            for b in branches:
                state = " · ".join((SCOPES[b["scope"]], b["state"])) if "scope" in b else ""
                lines.append("  ├ %s　%s　%s" % (b["key"], b["question"], state))
                if b.get("contrast"):
                    lines.append("  │  " + b["contrast"])
                for run in b.get("runs", []):
                    chosen = row.get("selected")
                    tag = "待确认" if chosen is None else "已选" if run["title"] in chosen else "未选，不执行"
                    if run.get("plain"):
                        lines.append("  │  %s　%s　%s（%s）" % (tag, run["title"], run["plain"],
                                                            readable.LANES[run["lane"]]))
                        lines.append("  │      判据　%s　输入　%s%s" % (run["test"], run["inputs"],
                                     "　来自 %s" % run["from_advisor"] if run.get("from_advisor") else ""))
                    else:
                        lines.append("  │  %s　%s　%s　%s" % (tag, run["title"], run["inputs"], run["test"]))
                for e in b["experiments"]:
                    lines.append("  │  %s [%s] %s　%s" % (e["id"], e["verdict"] or e["status"], e["title"], e["takeaway"] or ""))
            lines.append("  └ 准备与计时 %d 项，单列。复盘只对应具体比较，未判定总问题已解决。" % row["infra"])
    return "\n".join(lines) or "当前没有研究委托"
