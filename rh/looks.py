"""Ask the researcher to look at a figure.

AI vision is limited and a newcomer's eyes still catch things. The AI states what to look at,
what a normal figure would show and what would be unusual (and what that would mean). Only the
researcher answers, on the dashboard or in their own terminal. The AI's own reading stays folded
until the researcher has answered, so it does not anchor the answer.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import ledger, records
from .util import RHError, file_lock, find_project, next_id, now_iso, read_json, write_json

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
CHOICES = {"unusual": "看到了反常", "normal": "看起来正常", "unsure": "说不准"}
LIMITS = {"ask": 300, "normal": 300, "unusual": 300, "meaning": 300, "ai_view": 500}


def root(project: Path) -> Path:
    return Path(project) / "research" / "looks"


def _answers_path(project: Path) -> Path:
    return Path(project) / ".research" / "look_answers.jsonl"


def _clean(value: Any, key: str, required: bool) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise RHError("看图请求要写 %s" % {"ask": "请研究员看什么", "normal": "正常时是什么样",
                                              "unusual": "什么样算反常"}[key])
        return ""
    if not isinstance(value, str):
        raise RHError("%s 应为文字" % key)
    value = " ".join(value.split())
    if len(value) > LIMITS[key]:
        raise RHError("%s 太长（上限 %d 字），用一两句研究员能照着看的话" % (key, LIMITS[key]))
    return value


def new(project: Path, exp: str, figure: str, ask: str, normal: str, unusual: str,
        meaning: str = "", ai_view: str = "") -> Dict[str, Any]:
    project = Path(project)
    meta = ledger.load_meta(project, exp)
    base = (project / meta["_dir"]).resolve()
    target = (base / figure).resolve()
    try:
        inside = target.relative_to(base)
    except ValueError:
        raise RHError("图片要放在该实验目录里，例如 figures/xxx.png")
    if target.suffix.lower() not in IMAGE_SUFFIXES or not target.is_file() or target.stat().st_size > 20 * 1024 * 1024:
        raise RHError("找不到可显示的图片（png/jpg/gif/webp/svg，最大 20 MiB）：%s" % figure)
    row = {"exp": meta["id"], "figure": str(inside), "path": str(target.relative_to(project.resolve())),
           "ask": _clean(ask, "ask", True), "normal": _clean(normal, "normal", True),
           "unusual": _clean(unusual, "unusual", True), "meaning": _clean(meaning, "meaning", False),
           "ai_view": _clean(ai_view, "ai_view", False)}
    d = root(project)
    d.mkdir(parents=True, exist_ok=True)
    with file_lock(project / ".research" / "locks" / "looks.lock"):
        for old in list_looks(project):
            if (old["exp"], old["figure"], old["ask"]) == (row["exp"], row["figure"], row["ask"]):
                return dict(old, reused=True)
        lid = next_id(d, "LOOK", 3, "-")
        row = dict(id=lid, **row, created=now_iso(), by=os.environ.get("RH_AGENT") or "ai")
        write_json(d / ("%s.json" % lid), row)
    return row


def answer(project: Path, lid: str, choice: str, text: str = "", *, via: str = "cli") -> Dict[str, Any]:
    """Human only. The dashboard has already proven a human is acting (token and same origin)."""
    if via != "dashboard":
        records.require_human("回答看图请求")
    if choice not in CHOICES:
        raise RHError("请选择：看到了反常（unusual）/ 看起来正常（normal）/ 说不准（unsure）")
    if not isinstance(text, str) or len(text) > 2000:
        raise RHError("你的描述最多 2000 字")
    if not any(x["id"] == lid for x in list_looks(project)):
        raise RHError("找不到看图请求 %s" % lid)
    entry = {"id": lid, "choice": choice, "text": text.strip(), "at": now_iso(), "via": via}
    path = _answers_path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    with file_lock(Path(project) / ".research" / "locks" / "looks.lock"):
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    return entry


def _answers(project: Path) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    path = _answers_path(project)
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("choice") in CHOICES and isinstance(e.get("id"), str):
            out[e["id"]] = e
    return out


def list_looks(project: Path, exp: Optional[str] = None, open_only: bool = False) -> List[Dict[str, Any]]:
    d = root(project)
    if not d.is_dir():
        return []
    active = {e["id"] for e in ledger.list_exps(project)}
    answers = _answers(project)
    rows = []
    for f in sorted(d.glob("LOOK-*.json")):
        row = read_json(f)
        if not isinstance(row, dict) or row.get("exp") not in active or (exp and row.get("exp") != exp):
            continue
        row["answer"] = answers.get(row.get("id"))
        if not row["answer"] and row.pop("ai_view", ""):
            row["has_ai_view"] = True
        if open_only and row["answer"]:
            continue
        rows.append(row)
    return rows


def render(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return "没有看图请求"
    out = []
    for r in rows:
        a = r.get("answer")
        out.append("%s　%s　%s" % (r["id"], r["exp"], r["path"]))
        out.append("  请你看　" + r["ask"])
        out.append("  正常　" + r["normal"])
        out.append("  反常　" + r["unusual"] + (("　意味着　" + r["meaning"]) if r.get("meaning") else ""))
        out.append("  研究员　" + ("%s　%s" % (CHOICES[a["choice"]], a.get("text") or "") if a else "还没看"))
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh look", description="请研究员看图：AI 说清正常和反常的样子，研究员来判断")
    s = p.add_subparsers(dest="action", required=True)
    n = s.add_parser("new", help="登记一张需要研究员亲眼看的图")
    n.add_argument("--exp", required=True)
    n.add_argument("--figure", required=True, help="实验目录内的图片相对路径")
    n.add_argument("--ask", required=True, help="请研究员看什么")
    n.add_argument("--normal", required=True, help="正常时是什么样")
    n.add_argument("--unusual", required=True, help="什么样算反常")
    n.add_argument("--meaning", default="", help="如果反常，可能说明什么")
    n.add_argument("--ai-view", default="", help="AI 自己看到的和拿不准的地方，研究员回答后才展开")
    n.add_argument("--json", action="store_true")
    ls = s.add_parser("list")
    ls.add_argument("--exp")
    ls.add_argument("--open", action="store_true", help="只看研究员还没回答的")
    ls.add_argument("--json", action="store_true")
    a = s.add_parser("answer", help="研究员回答（只能在独立终端或看板）")
    a.add_argument("id")
    a.add_argument("--choice", required=True, choices=sorted(CHOICES))
    a.add_argument("--text", default="")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    project = find_project()
    if args.action == "new":
        row = new(project, args.exp, args.figure, args.ask, args.normal, args.unusual, args.meaning, args.ai_view)
        print(json.dumps(row, ensure_ascii=False, indent=2) if args.json else
              "%s %s，等研究员在看板「待你处理」里看图" % (row["id"], "已存在" if row.get("reused") else "已登记"))
    elif args.action == "list":
        rows = list_looks(project, args.exp, args.open)
        print(json.dumps(rows, ensure_ascii=False, indent=2) if args.json else render(rows))
    else:
        answer(project, args.id, args.choice, args.text)
        print("已记下你的判断")
    return 0
