"""Reconstruct disposable readers. No checkout is itself an executable research ledger."""
from __future__ import annotations

import json
import os
import sys
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

from rh import boardmd, constraints, ledger, notes, outline, records, story
from rh.util import atomic_write, read_json, write_json
from . import corpus
from .snapshot import ROOT, digest, only


def project_view(src, base):
    """base must be new, never a live project. Projected events have no edit history."""
    dest = base / "review"
    dest.mkdir()
    for name in ("research", "experiments"):
        tree = src / name
        if tree.is_dir():
            shutil.copytree(tree, dest / name)
    ctx = src / "context"
    state = dest / ".research"
    write_json(state / "project.json", read_json(ctx / "project.json"))
    for row in read_json(ctx / "handoffs.json", []):
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", row["id"]):
            raise ValueError("无效交接编号")
        write_json(state / "handoffs" / row["id"] / "meta.json", row)
    packs = read_json(ctx / "packs.json", {})
    write_json(state / "packs.json", packs)
    for name in packs:
        if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name):
            desk = ROOT.parents[1] / name / "desk.json"
            if desk.is_file():
                write_json(dest / "research/packs" / name / "desk.json", read_json(desk))
    hidden = read_json(ctx / "withdrawn.json")
    write_json(state / "exp-visibility.json", {"kept": [], "withdrawn": {k: [] for k in hidden}})
    (dest / "research/charter.md").rename(dest / "research/project.md")
    for n in read_json(ctx / "notes.json"):
        ev = only(n, "id type text about why by via")
        notes._append(dest, dict(ev, op="add", at=n["created"]))
        if n.get("pinned"):
            notes._append(dest, dict(id=n["id"], op="pin", at=n["updated"]))
        if n["status"] == "done":
            notes._append(dest, dict(id=n["id"], op="done", at=n["updated"], text=n.get("done_note", "")))
    events = []
    for r in read_json(ctx / "focus.json"):
        for key, op in (("starred", "star"), ("promoted_to", "promote"), ("verdict", "judge")):
            if r.get(key) and r[key] != "pending":
                events.append(dict(id=r["id"], op=op, text=r[key]))
        events.extend(dict(n, id=r["id"], op="note") for n in r.get("notes", []))
    json_lines(state / "curation.jsonl", events)
    answers = [read_json(f).get("answer") for f in (dest / "research/looks").glob("LOOK-*.json")]
    json_lines(state / "look_answers.jsonl", [a for a in answers if a])
    for e in ledger.list_exps(dest):
        atomic_write(dest / e["_dir"] / "summary.md", ledger.render_summary(e))
    return dest


def json_lines(path, items):
    atomic_write(path, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in items))


@contextmanager
def preview(src, atlas=None):
    with tempfile.TemporaryDirectory(prefix="rh-review-") as d:
        base = Path(d)
        proj = project_view(src, base)
        home = base / "home"
        home.mkdir()
        # BM25 updates index.json even for a read-only search. Cache only under this HOME.
        (home / ".research-cards").mkdir()
        (home / ".research-cards/cards").symlink_to(src.resolve() / "cards", target_is_directory=True)
        if atlas:
            corpus.restore(atlas, home / ".research-atlas/atlas.db")
        env = {"PATH": os.pathsep.join([os.path.dirname(sys.executable), "/usr/bin", "/bin"]),
               "LANG": "C.UTF-8", "HOME": str(home), "RH_PROJECT": str(proj), "RH_AGENT": "review",
               "RH_DASH_READONLY": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"}
        yield proj, env


def compare_files(exp):
    matched, drift = 0, []
    for name, sha in read_json(exp / "fingerprints.json", {}).items():
        if not re.fullmatch(r"(src|scripts|configs)/[\w.-]+/[\w.-]+", name):
            continue
        file = ROOT / name
        if file.is_file() and digest(file) == sha:
            matched += 1
        else:
            drift.append(name)
    return matched, drift


def index(src, previous=None):
    """Readable first screen. Generate from the same projected records the dashboard uses."""
    with preview(src) as (proj, _):
        rows = {row["id"]: row for row in records.list_records(proj, "task")}
        pending = records.list_records(proj, "decision", "open")
        board = boardmd.render(proj).replace(str(proj) + "/", "").replace(str(proj), ".")
        # Keep repeat exports byte-identical when only the generated time would change.
        if previous and (previous / "BOARD.md").is_file():
            old = (previous / "BOARD.md").read_text(encoding="utf-8")
            if old.partition("\n")[2] == board.partition("\n")[2]:
                board = old
        atomic_write(src / "BOARD.md", board)
        lines = ["# 课题交接", "", "先读[看板摘要](BOARD.md)（接力进度、等研究员处理的事、硬约束、各主线），"
                 "再读[课题目标](research/charter.md)、[约束](research/CONSTRAINTS.md)、"
                 "[协作共识](research/shared.md)和[研究员笔记](context/notes.json)。"
                 "实验和批准状态以服务器为准。", "", "## 主线和轮次", ""]
        trees = outline.trees(proj)
        if not trees:
            lines.append("当前没有活动主线。")
        for tree in trees:
            tid = tree["root"]
            item = story.line(proj, tid)
            path = "lines/" + tid + ".md"
            atomic_write(src / path, story.render(item) + "\n")
            lines.append(f"- [{tid}　{rows[tid]['title']}]({path})")
            for r in tree["rounds"]:
                rid = r["id"]
                stage = {"approved": "方案已批", "awaiting_plan": "待设计", "plan_ready": "方案待审",
                         "changes_requested": "待改稿"}.get(r.get("stage"), r["status"])
                if r["status"] == "review":
                    stage = "待验收"
                if r["withdrawn"]:
                    stage = "只保留问题"
                lines.append(f"  - [{rid}](research/tasks/{rid}.md)　{stage}")
        lines += ["", "## 待研究员决定", ""]
        for d in pending:
            lines.append("- [{id}　{title}](research/decisions/{id}.md)".format(**d))
        if not pending:
            lines.append("没有未决记录。")
        lines += ["", "## 研究实验", ""]
        experiments = ledger.list_exps(proj)
        if not any(ledger.infer_category(e) == "research" for e in experiments):
            lines.append("当前没有活动研究实验。")
        for e in experiments:
            view = ledger.human_view(proj, e)
            if view["category"] == "infra":
                continue
            key = e["id"]
            lines.append(f"- [{key}　{e['title']}]({e['_dir']}/meta.json)　{view['takeaway']}")
            if view["tables"]:
                lines.append("  - " + " · ".join("[%s](%s)" % (Path(t).stem, t) for t in view["tables"]))
            if view["figures"]:
                lines.append("  - " + " · ".join("[%s](%s)" % (Path(t).stem, t) for t in view["figures"]))
        preparation = [e for e in experiments if ledger.infer_category(e) == "infra"]
        if preparation:
            lines += ["", "## 本地登记过的准备和核查", ""]
            for e in preparation:
                lines.append("- [{id}　{title}]({_dir}/meta.json)".format(**e))
        materials = sorted((src / "materials").rglob("*.md"))
        if materials:
            lines += ["", "## 复核材料", ""]
            for f in materials:
                lines.append("- [{0}]({0})".format(f.relative_to(src)))
        withheld = read_json(src / "context/withheld.json", [])
        if withheld:
            lines += ["", "## 只留在服务器的附件", "",
                      "这些文件像病例图、裁图或逐样本表，按约定不公开。需要时请研究员在服务器查看。", ""]
            lines += ["- {exp}　{file}　{reason}".format(**w) for w in withheld[:60]]
            if len(withheld) > 60:
                lines.append("- 另有 %d 项，见 [context/withheld.json](context/withheld.json)" % (len(withheld) - 60))
        lines += ["", "## 知识库", ""]
        for group in (
            [("本地检索记录", "research/lit/"), ("网页检索问题", "research/lit/web/"), ("顶会筛选依据", "context/venue-audit/")],
            [("研究员的方向记录", "research/DIRECTION.md"), ("交接记录", "context/handoffs.json")],
            [("活动发现和批注", "context/focus.json"), ("各主线线索", "context/gradients.json")],
            [("文献台账", "research/lit/library.json"), ("待读", "research/lit/inbox.json"), ("方法卡", "cards/")],
            [("数据来源", "context/datasets.json"), ("分组、重合与限制", "context/data-checks.json"),
             ("派生裁图统计", "context/crop-registry.json")],
        ):
            links = [f"[{title}]({path})" for title, path in group if (src / path).exists()]
            if links:
                lines.append("- " + " · ".join(links))
        lines.append("")
        atomic_write(src / "README.md", "\n".join(lines))
        counts = {"tasks": len(rows), "lines": len(trees), "notes": len(notes.list_notes(proj)),
                  "decisions": len(records.list_records(proj, "decision")), "constraints": len(constraints.active(proj)),
                  "research": sum(ledger.infer_category(e) == "research" for e in experiments),
                  "infra": sum(ledger.infer_category(e) == "infra" for e in experiments),
                  "papers": len(read_json(src / "research/lit/library.json")),
                  "cards": len(list((src / "cards").glob("*.md"))),
                  "checks": len(read_json(src / "context/data-checks.json"))}
        write_json(src / "manifest.json", {"counts": counts, "files": hashes(src)})
        return counts


def hashes(tree):
    return {str(f.relative_to(tree)): digest(f) for f in sorted(tree.rglob("*"))
            if f.is_file() and f != tree / "manifest.json"}


def validate(src):
    bad = [f for f in src.rglob("*") if f.is_symlink() or (f.is_file() and f.suffix not in
           {".md", ".json", ".jsonl", ".csv", ".tsv", ".png", ".html", ".yaml", ".yml", ".toml"})]
    if bad or hashes(src) != read_json(src / "manifest.json")["files"]:
        raise ValueError("快照缺件、内容变化或多出未知文件，请核对 git diff")
    with preview(src) as (p, _):
        from rh.dashboard.server import Views
        view = Views(p)
        summary = view.summary()
        counts = read_json(src / "manifest.json")["counts"]
        for key in ("research", "infra"):
            if summary["counts"]["exp_" + key] != counts[key]:
                raise ValueError("看板实验数量不一致")
        if counts["papers"] != summary["n_papers"]:
            raise ValueError("文献数量不一致")
        for tree in outline.trees(p):
            item = story.line(p, tree["root"])
            if story.render(item).strip() != (src / "lines" / (tree["root"] + ".md")).read_text().strip():
                raise ValueError("研究脉络与证据不一致 " + tree["root"])
        for e in ledger.list_exps(p):
            item = view.experiment(e["id"])
            for key in ("figures", "tables"):
                if any(not (p / path).is_file() for path in item["human"][key]):
                    raise ValueError("附件缺失 " + e["id"])
            folder = src / e["_dir"]
            matched, diff = compare_files(folder)
            print(f"{e['id']}　{matched} 份源码或配置与运行时一致", "　有变动 " + ", ".join(diff) if diff else "")
        if {n["id"] for n in notes.list_notes(p)} != {n["id"] for n in read_json(src / "context/notes.json")}:
            raise ValueError("有效笔记缺失")
        print(counts)
