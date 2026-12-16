#!/usr/bin/env python3
"""只读复核课题。直接运行显示交接索引，用 --help 查看命令。"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
sys.path.insert(0, str(REPO))

from portable import corpus, preview, snapshot
from rh import capacity, datachecks
from rh.util import RHError, read_json

SNAP = ROOT / "snapshot"
ATLAS = ROOT / "atlas"
READS = {
    "task": ("tree", "story", "show", "list"), "exp": ("list", "show", "compare"),
    "why": ("tree", "show", "list"), "decide": ("show", "list"), "note": ("list",),
    "gradient": ("list",), "consult": ("show", "list"), "look": ("list",),
    "cards": ("search", "list", "show"), "atlas": ("search", "show", "status", "transfer", "gaps", "borrow"),
    "playbook": ("search", "lenses"), "lit": ("list", "show"), "web": ("list", "show"),
}
HELP = """在课题目录运行 python3 cloud.py，或在仓库根目录运行 ./bin/cloud。

  status                       本地同步时的进度
  task tree --overview          主线和原始问题
  task story <主线编号>         按轮回顾
  task show <轮次编号>          方案、文献依据和反馈
  exp list                      活动实验
  exp show <实验编号>           查看实验摘要
  exp compare <编号1> <编号2>  核对生效参数
  data Raabin                   查分组和泄漏风险
  papers "CLS token"            在课题文献台账查找
  atlas search "pooling"        在全库检索，可加 --top 5
  cards search "DinoBloom"      按方法检索
  atlas borrow --brief FILE     在精选论文中按结构和反例检索
  dash --port 8765              只读桌面看板
  size                          查看整个分支的 Gemini 导入容量与大文件
  check                         容量、快照完整性与离线检索测试
  refresh --project PATH        服务器从活动记录重新导出，可加 --atlas
"""


def query(command, terms):
    needle = " ".join(terms).casefold()
    if command == "data":
        rows = read_json(SNAP / "context/data-checks.json")
        matches = [c for c in rows if needle in " ".join([c["id"], c["name"], *c["aliases"]]).casefold()]
        print("来源为服务器导出时的核查，未在云端读取数据原件。")
        print(datachecks.render({"guide": datachecks.GUIDE["pair"], "checks": matches}, not needle))
    else:
        rows = read_json(SNAP / "research/lit/library.json")
        matches = [r for r in rows if needle in json.dumps(r, ensure_ascii=False).casefold()]
        matches.sort(key=lambda r: needle not in r["title"].casefold())
        for r in matches[:15]:
            print(r["title"], r.get("year"), r.get("venue"), r.get("verify"), r.get("read_depth"))
            print(" ", r["key"], r.get("url", ""))
        print("命中", len(matches), "条，最多显示 15 条。完整资料在 snapshot/research/lit/library.json。")


def size(verbose=False):
    stats = capacity.inspect(REPO)
    print(capacity.describe(stats))
    if verbose or stats["near"]:
        for path, count in stats["largest"]:
            print(f"  {count:>10,} 字节  {path}")
    if verbose:
        hint = capacity.history_hint(REPO)
        if hint:
            print(hint)
    capacity.require_fit(stats)


def check():
    size()
    preview.validate(SNAP)
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "atlas.db"
        print(corpus.restore(ATLAS, db))
        with corpus.Atlas(db, read_only=True) as atlas:
            if not atlas.search("transformer", top=2):
                raise ValueError("没有检索到测试条目")


def refresh(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--data", type=Path, default=Path.home() / "dataset")
    parser.add_argument("--atlas", action="store_true")
    opts = parser.parse_args(argv)
    # Only replace generated trees. Never overwrite local edits to the snapshot or live code.
    if SNAP.exists() and preview.hashes(SNAP) != read_json(SNAP / "manifest.json")["files"]:
        raise ValueError("快照中有独立编辑，先保留或移出该内容再刷新")
    with tempfile.TemporaryDirectory(prefix=".refresh-", dir=ROOT) as d:
        base = Path(d)
        tree = base / "snapshot"
        snapshot.build(opts.project, tree, opts.data)
        preview.index(tree, previous=SNAP)
        preview.validate(tree)
        if opts.atlas:
            corpus.export(base / "atlas", opts.project / ".research/knowledge/atlas/atlas.db")
            corpus.restore(base / "atlas", base / "test.db")
        for target in ([SNAP, ATLAS] if opts.atlas else [SNAP]):
            backup = base / ("old-" + target.name)
            if target.exists():
                target.rename(backup)
            try:
                (base / target.name).rename(target)
            except BaseException:
                if backup.exists():
                    backup.rename(target)
                raise
    print("已刷新工作树。请核对 Git 差异后提交并推送。")


def main(args):
    if not args:
        print((SNAP / "README.md").read_text(encoding="utf-8"))
        return 0
    cmd, *rest = args
    if cmd in ("-h", "--help", "help"):
        print(HELP)
    elif cmd == "refresh":
        refresh(rest)
    elif cmd == "check":
        check()
    elif cmd == "size":
        size(verbose=True)
    elif cmd in ("data", "papers"):
        query(cmd, rest)
    else:
        if cmd == "dash":
            parser = argparse.ArgumentParser()
            parser.add_argument("--port", type=int, default=8765)
            parser.add_argument("--check", action="store_true")
            opts = parser.parse_args(rest)
            args = ["dash", "--read-only", "--port", str(opts.port)] + (["--check"] if opts.check else [])
        elif cmd == "status" and rest in ([], ["--json"]):
            pass
        elif cmd not in READS or not rest or rest[0] not in READS[cmd]:
            raise ValueError("仅开放读取操作。\n" + HELP)
        if args[:2] == ["atlas", "borrow"]:
            parser = argparse.ArgumentParser(allow_abbrev=False)
            parser.add_argument("--brief", type=Path, required=True)
            parser.add_argument("--top", type=int, default=9)
            parser.add_argument("--json", action="store_true")
            opts = parser.parse_args(args[2:])
            args = ["atlas", "borrow", "--brief", str(opts.brief.resolve()), "--lexical",
                    "--top", str(opts.top)] + (["--json"] if opts.json else [])
        if any(arg.startswith(("--proj", "--db", "--out")) for arg in args):
            raise ValueError("不能指定其他课题或数据库")
        with preview.preview(SNAP, ATLAS if cmd in ("atlas", "dash") else None) as (project, env):
            return subprocess.call([sys.executable, REPO / "bin/rh", *args], env=env, cwd=project)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RHError, ValueError, OSError) as exc:
        sys.exit(str(exc))
    except KeyboardInterrupt:
        sys.exit(130)
