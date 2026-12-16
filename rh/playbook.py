"""Playbook: a growing library of ways to explore, analyse and diagnose CV / ML / DL projects.

Three layers (later layers override earlier ones by id):
  seed     <harness>/playbook/entries/        shipped with the plugin, general only, read-only
  general  $RH_PLAYBOOK_HOME/entries/         this machine, shared by every project (default ~/.research-playbook)
  project  <project>/research/playbook/       this project only (pack entries are copied here)

Domain packs (<harness>/packs/<name>/) carry everything domain-specific: lenses, venues, clinical
sources, baseline notes. `rh pack apply` copies them into a project, so the plugin itself stays
general and deleting packs/ never breaks a project. See docs/DESIGN_SOUL.md ⑩.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from . import ledger, records
from .util import RH_HOME, RHError, as_list, atomic_write, file_lock, find_project, now_iso, read_doc, read_json, slugify, today, write_doc, write_json

KINDS = {
    "lens": "体检镜头：从哪个角度给数据、模型、评测做体检",
    "pattern": "motivation 模式：好论文怎样从现象抓到痛点",
    "fix": "常见简单修复：痛点第③条必须先真跑的对照",
    "tool": "分析工具：含其他领域的成熟分析手段",
    "pitfall": "分析陷阱：容易得出错误结论的地方",
    "protocol": "实验协议：怎样做才可信",
}
STATUSES = ("seed", "needs_check", "verified", "retired")
REQUIRED = ("id", "title", "kind", "tags", "status", "sources")
SECTIONS = ("什么时候用", "最小做法", "看什么信号")
ID_RE = re.compile(r"^[a-z]+\.[a-z0-9][a-z0-9-]{1,60}$")


def seed_dir() -> Path:
    return RH_HOME / "playbook" / "entries"


def general_dir() -> Path:
    return Path(os.environ.get("RH_PLAYBOOK_HOME") or "~/.research-playbook").expanduser() / "entries"


def project_dir(project: Path) -> Path:
    return Path(project) / "research" / "playbook"


def packs_root() -> Path:
    return RH_HOME / "packs"


def _layers(project: Optional[Path]) -> List[tuple]:
    out = [("seed", seed_dir()), ("general", general_dir())]
    if project:
        out.append(("project", project_dir(project)))
    return out


def _load(path: Path, layer: str) -> Dict[str, Any]:
    meta, body = read_doc(path)
    meta = dict(meta)
    meta["_layer"], meta["_path"], meta["_body"] = layer, str(path), body
    return meta


def entries(project: Optional[Path] = None, include_retired: bool = False) -> List[Dict[str, Any]]:
    found: Dict[str, Dict[str, Any]] = {}
    for layer, d in _layers(project):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.md")):
            try:
                e = _load(p, layer)
            except Exception:  # keep listing even if one file is malformed
                continue
            if isinstance(e.get("id"), str):
                found[e["id"]] = e
    rows = list(found.values())
    if not include_retired:
        rows = [e for e in rows if e.get("status") != "retired"]
    return sorted(rows, key=lambda e: (list(KINDS).index(e.get("kind")) if e.get("kind") in KINDS else 99, e["id"]))


def get(project: Optional[Path], eid: str) -> Dict[str, Any]:
    for e in entries(project, include_retired=True):
        if e["id"] == eid:
            return e
    raise RHError("playbook 中没有 %s（rh playbook search …）" % eid)


_TOKEN = re.compile(r"[a-z0-9][a-z0-9+-]*|[一-鿿]{2,}")


def search(project: Optional[Path], query: str, kind: Optional[str] = None, limit: int = 12, *, diverse: bool = False) -> List[Dict[str, Any]]:
    q = query.lower()
    toks = set(_TOKEN.findall(q))
    for chunk in re.findall(r"[一-鿿]+", q):  # Chinese: also score 2-char shingles
        toks.update(chunk[i:i + 2] for i in range(len(chunk) - 1))
    scored = []
    for e in entries(project):
        if kind and e.get("kind") != kind:
            continue
        title = str(e.get("title", "")).lower()
        tags = " ".join(str(t) for t in as_list(e.get("tags")) + as_list(e.get("applies_to")) + [e.get("family", "")]).lower()
        body = e["_body"].lower()
        score = sum(3 * (t in title) + 2 * (t in tags) + (t in body) for t in toks)
        if score:
            scored.append((score, e))
    scored.sort(key=lambda x: -x[0])
    if diverse:
        seen, first, rest = set(), [], []
        for pair in scored:
            row = pair[1]
            group = row.get("family") or row["kind"]
            (rest if group in seen else first).append(pair)
            seen.add(group)
        scored = first + rest
    return [e for _, e in scored[:limit]]


# ─── leak check: keep general layers free of domain words ──────────────────

def pack_manifests() -> List[Dict[str, Any]]:
    out = []
    root = packs_root()
    for p in sorted(root.glob("*/pack.json")) if root.is_dir() else []:
        data = read_json(p, None)
        if isinstance(data, dict):
            data["_dir"] = str(p.parent)
            out.append(data)
    return out


def leak_terms(project: Optional[Path] = None) -> List[str]:
    terms = [str(t) for m in pack_manifests() for t in m.get("leak_terms", [])]
    if project:
        for m in (read_json(Path(project) / ".research" / "packs.json", {}) or {}).values():
            if isinstance(m, dict):
                terms += [str(t) for t in m.get("leak_terms", [])]
        extra = project_dir(project) / "LEAK_TERMS.txt"
        if extra.is_file():
            terms += [ln.strip() for ln in extra.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    return sorted(set(t for t in terms if t.strip()))


def find_leaks(text: str, terms: Iterable[str]) -> List[str]:
    hits = []
    for t in terms:
        if re.fullmatch(r"[\x00-\x7f]+", t):
            if re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(t), text, re.I):
                hits.append(t)
        elif t in text:
            hits.append(t)
    return hits


# ─── writing ───────────────────────────────────────────────────────────────

def _render(meta: Dict[str, Any], body: str) -> str:
    return body if body.startswith("\n") else "\n" + body


def add(project: Path, title: str, kind: str, tags: List[str], body: str, *, scope: str = "project",
        sources: Optional[List[Dict[str, Any]]] = None, applies_to: Optional[List[str]] = None,
        cost: str = "", eid: str = "") -> Dict[str, Any]:
    if kind not in KINDS:
        raise RHError("kind 可选：" + ", ".join(KINDS))
    if scope not in ("project", "general"):
        raise RHError("scope 只能是 project 或 general（种子库随插件发布，改种子请走仓库）")
    title = (title or "").strip()
    if len(title) < 4:
        raise RHError("请给条目一个能看懂的标题")
    missing = [s for s in SECTIONS if "## " + s not in body]
    if missing:
        raise RHError("正文需要这些小节：" + "、".join("## " + s for s in missing))
    eid = eid or "%s.%s" % (kind, slugify(title, 40).lower().strip("-") or "entry")
    if not ID_RE.match(eid):
        # ASCII-only ids need a stable discriminator even for entirely non-Latin titles.
        stem = re.sub(r"[^a-z0-9-]+", "-", eid.split(".", 1)[-1].lower()).strip("-")[:45]
        eid = "%s.%s-%s" % (kind, stem or "entry", hashlib.sha256(title.encode("utf-8")).hexdigest()[:12])
    if scope == "general":
        payload = json.dumps([eid, title, tags, applies_to, sources, cost, body], ensure_ascii=False)
        hits = find_leaks(payload, leak_terms(project))
        if hits:
            raise RHError("通用库不能含领域专有词：%s。去掉领域名仍成立就改写后再放通用库，否则放本课题库" % "、".join(hits))
    d = general_dir() if scope == "general" else project_dir(project)
    d.mkdir(parents=True, exist_ok=True)
    lock = d.parent/"playbook.lock" if scope == "general" else Path(project)/".research/locks/playbook.lock"
    with file_lock(lock):
        if (d/(eid+".md")).exists() or any(e["id"] == eid for e in entries(project, include_retired=True)):
            raise RHError("已有条目 %s：请用 rh playbook show 查看，补充经验请改原条目或换标题" % eid)
        meta = {"id": eid, "title": title, "kind": kind, "tags": [str(t) for t in tags], "applies_to": applies_to or [],
                "cost": cost, "sources": sources or [], "status": "needs_check", "scope": scope,
                "added_by": os.environ.get("RH_AGENT", "human"), "added": today()}
        path = d / (eid + ".md")
        write_doc(path, meta, _render(meta, body))
    return dict(meta, _path=str(path))


def promote(project: Path, eid: str) -> Dict[str, Any]:
    with file_lock(Path(project)/".research/locks/playbook.lock"), file_lock(general_dir().parent/"playbook.lock"):
        return _promote(project, eid)


def _promote(project: Path, eid: str) -> Dict[str, Any]:
    e = get(project, eid)
    if e["_layer"] != "project":
        raise RHError("%s 不在本课题库（当前在 %s）" % (eid, e["_layer"]))
    src = Path(e["_path"])
    if not ID_RE.fullmatch(eid) or src.stem != eid or src.is_symlink() or src.parent.resolve() != project_dir(project).resolve():
        raise RHError("经验条目名称或路径异常，保留原件")
    if str(e.get("scope", "")).startswith("pack:"):
        raise RHError("领域包条目属于领域，不进通用库")
    text = json.dumps({k: v for k, v in e.items() if not k.startswith("_")}, ensure_ascii=False) + e["_body"]
    hits = find_leaks(text, leak_terms(project))
    if hits:
        raise RHError("含领域专有词：%s。改写为通用说法（去掉具体疾病、器官、细胞、数据集、模型名）后再升级" % "、".join(hits))
    general_dir().mkdir(parents=True, exist_ok=True)
    meta = {k: v for k, v in e.items() if not k.startswith("_")}
    meta.update(scope="general", promoted=today())
    dst = general_dir() / Path(e["_path"]).name
    if dst.exists():
        raise RHError("通用库已有同名条目 %s" % dst.name)
    write_doc(dst, meta, e["_body"])
    Path(e["_path"]).unlink()
    return dict(meta, _path=str(dst))


def lint(project: Optional[Path] = None, layers: Iterable[str] = ("seed",)) -> List[str]:
    """Problems in shipped or local entries; seed entries must be general."""
    problems = []
    terms = leak_terms(None)
    seen = {}
    dirs = [(l, d) for l, d in _layers(project) if l in layers]
    dirs += [("pack:" + Path(m["_dir"]).name, Path(m["_dir"]) / "playbook") for m in pack_manifests() if "pack" in layers]
    for layer, d in dirs:
        for p in sorted(d.glob("*.md")) if d.is_dir() else []:
            try:
                meta, body = read_doc(p)
            except Exception as exc:
                problems.append("%s: frontmatter 解析失败 %s" % (p.name, exc))
                continue
            for k in REQUIRED:
                if k not in meta:
                    problems.append("%s: 缺字段 %s" % (p.name, k))
            if meta.get("kind") not in KINDS:
                problems.append("%s: kind 无效 %r" % (p.name, meta.get("kind")))
            if meta.get("status") not in STATUSES:
                problems.append("%s: status 无效 %r" % (p.name, meta.get("status")))
            if not ID_RE.match(str(meta.get("id", ""))) or not str(meta.get("id", "")).startswith(str(meta.get("kind")) + "."):
                problems.append("%s: id 应为 <kind>.<短横线名>" % p.name)
            if p.stem != meta.get("id"):
                problems.append("%s: 文件名应与 id 一致" % p.name)
            for s in SECTIONS:
                if "## " + s not in body:
                    problems.append("%s: 缺小节 ## %s" % (p.name, s))
            if not meta.get("sources") and meta.get("kind") != "protocol":
                problems.append("%s: 缺来源（sources）" % p.name)
            if meta.get("id") in seen:
                problems.append("%s: id 与 %s 重复" % (p.name, seen[meta["id"]]))
            seen[meta.get("id")] = p.name
            if layer == "seed":
                hits = find_leaks(p.read_text(encoding="utf-8"), terms)
                if hits:
                    problems.append("%s: 种子库含领域专有词 %s（应放 packs/）" % (p.name, "、".join(hits)))
    return problems


def lenses(project: Optional[Path] = None) -> Dict[str, List[Dict[str, Any]]]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for e in entries(project):
        if e.get("kind") == "lens":
            groups.setdefault(str(e.get("family") or "其他"), []).append(e)
    return groups


def coverage(project: Path) -> Dict[str, Any]:
    """Which lens families have exploration experiments or findings so far (diversity check)."""
    used: Dict[str, List[str]] = {}
    for m in ledger.list_exps(project):
        if m.get("lens"):
            used.setdefault(str(m["lens"]), []).append(m["id"])
    for f in records.list_records(project, "finding"):
        if f.get("lens"):
            used.setdefault(str(f["lens"]), []).append(f["id"])
    fams = lenses(project)
    out = []
    for fam, rows in fams.items():
        ids = {e["id"] for e in rows}
        hit = {k: v for k, v in used.items() if k in ids}
        out.append({"family": fam, "lenses": len(rows), "used": sorted(hit), "refs": sorted({x for v in hit.values() for x in v})})
    unknown = sorted(k for k in used if not any(k in {e["id"] for e in rows} for rows in fams.values()))
    return {"families": out, "uncovered": [f["family"] for f in out if not f["used"]], "unknown_lenses": unknown}


# ─── packs ─────────────────────────────────────────────────────────────────

def pack(name: str) -> Dict[str, Any]:
    for m in pack_manifests():
        if Path(m["_dir"]).name == name or m.get("name") == name:
            return m
    raise RHError("找不到领域包 %s（rh pack list）" % name)


def applied(project: Path) -> Dict[str, Any]:
    return read_json(Path(project) / ".research" / "packs.json", {}) or {}


def apply_pack(project: Path, name: str, _chain: tuple = ()) -> Dict[str, Any]:
    m = pack(name)
    src = Path(m["_dir"])
    if not re.fullmatch("[a-z0-9][a-z0-9_-]*", name) or m.get("name") != src.name:
        raise RHError("领域包名称与目录不一致")
    for rel in m.get("docs", []):
        if not isinstance(rel, str) or Path(rel).is_absolute() or ".." in Path(rel).parts or not (src/rel).is_file():
            raise RHError("请核对领域包资料的相对路径")
        if (src/rel).resolve() != src/rel or (Path(project).resolve()/"research/packs"/name/rel).resolve() != Path(project).resolve()/"research/packs"/name/rel:
            raise RHError("领域资料不得经过链接")
    report: Dict[str, Any] = {"pack": name, "playbook": [], "docs": [], "venues": {}, "dependencies": []}
    for dep in m.get("depends_on", []):
        if dep == name or dep in _chain:
            raise RHError("领域包循环依赖：%s" % " → ".join(_chain + (dep,)))
        if dep not in applied(project):
            apply_pack(project, dep, _chain + (name,))
            report["dependencies"].append(dep)
    with file_lock(Path(project) / ".research" / "locks" / "playbook.lock"):
        pd = project_dir(project)
        pd.mkdir(parents=True, exist_ok=True)
        for p in sorted((src / "playbook").glob("*.md")) if (src / "playbook").is_dir() else []:
            dst = pd / p.name
            if dst.exists():
                continue  # never overwrite a project's edited copy
            meta, body = read_doc(p)
            meta["scope"] = "pack:" + name
            write_doc(dst, meta, body)
            report["playbook"].append(meta.get("id"))
        docs = Path(project) / "research" / "packs" / name
        for rel in m.get("docs", []):
            f = src / rel
            if f.is_file():
                (docs / rel).parent.mkdir(parents=True, exist_ok=True)
                if not (docs / rel).exists():
                    shutil.copyfile(f, docs / rel)
                    report["docs"].append(rel)
        v = m.get("venues") or {}
        if v:
            path = Path(project) / "research" / "lit" / "venue_policy.json"
            policy = read_json(path) if path.exists() else {}
            if not isinstance(policy,dict):
                raise RHError("课题文献准入设置损坏，已保留原文件")
            for key in ("whitelist", "solid", "official_hosts", "pain_evidence"):
                cur = [str(x) for x in policy.get(key, [])]
                add = [str(x) for x in v.get(key, []) if str(x) not in cur]
                if add:
                    policy[key] = cur + add
                    report["venues"][key] = add
            if v.get("journal_if"):
                for journal, value in v["journal_if"].items():
                    policy.setdefault("journal_if", {}).setdefault(journal, value)
                report["venues"]["journal_if"] = sorted(v["journal_if"])
            if isinstance(v.get("borrow_add"), dict):
                cur = policy.setdefault("borrow_add", {})
                for k, names in v["borrow_add"].items():
                    cur[k] = sorted(set(cur.get(k, [])) | set(names))
            path.parent.mkdir(parents=True, exist_ok=True)
            write_json(path, policy)
        state = applied(project)
        if state.get(name, {}).get("version") == m.get("version"):
            return report
        state[name] = {"applied_at": now_iso(), "version": m.get("version"), "title": m.get("title"),
                       "leak_terms": m.get("leak_terms", []), "venues": report["venues"]}
        write_json(Path(project) / ".research" / "packs.json", state)
    return report


# ─── CLI ───────────────────────────────────────────────────────────────────

def _print_entries(rows: List[Dict[str, Any]]) -> None:
    for e in rows:
        mark = {"seed": "·", "general": "◆", "project": "★"}.get(e["_layer"], " ")
        print("%s %-42s %-9s %s%s" % (mark, e["id"], e.get("kind"), e.get("title"),
                                      "" if e.get("status") in ("verified",) else "  [%s]" % e.get("status")))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="rh playbook", description="探索与分析套路库（种子 · 本机通用 · 本课题）")
    s = p.add_subparsers(dest="action", required=True)
    ls = s.add_parser("list")
    ls.add_argument("--kind", choices=list(KINDS))
    ls.add_argument("--layer", choices=("seed", "general", "project"))
    ls.add_argument("--json", action="store_true")
    sr = s.add_parser("search")
    sr.add_argument("query")
    sr.add_argument("--kind", choices=list(KINDS))
    sr.add_argument("--json", action="store_true")
    sr.add_argument("--diverse", action="store_true", help="相关条目中先展示各家族最匹配的一条")
    s.add_parser("show").add_argument("id")
    s.add_parser("lenses", help="按家族列出体检镜头（探索时逐族检查覆盖）")
    s.add_parser("coverage", help="本课题已用和未用的镜头家族")
    ad = s.add_parser("add", help="新增条目（AI 学到的新经验）；正文需含 什么时候用 / 最小做法 / 看什么信号")
    ad.add_argument("--title", required=True)
    ad.add_argument("--kind", required=True, choices=list(KINDS))
    ad.add_argument("--tags", default="", help="逗号分隔")
    ad.add_argument("--scope", default="project", choices=("project", "general"),
                    help="去掉领域名仍成立、能用于两类以上任务 → general；否则 project")
    ad.add_argument("--body-file", required=True)
    ad.add_argument("--source", action="append", default=[], help="出处（题名 · 会议 年份），可重复")
    ad.add_argument("--cost", default="")
    ad.add_argument("--id", default="")
    s.add_parser("promote", help="本课题条目 → 本机通用库（会做领域词检查）").add_argument("id")
    lt = s.add_parser("lint", help="检查条目格式与领域词")
    lt.add_argument("--layer", action="append", choices=("seed", "general", "project", "pack"))
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        project = find_project(required=False)
        a = args.action
        if a == "list":
            rows = [e for e in entries(project) if (not args.kind or e.get("kind") == args.kind)
                    and (not args.layer or e["_layer"] == args.layer)]
            if args.json:
                print(json.dumps([{k: v for k, v in e.items() if k != "_body"} for e in rows], ensure_ascii=False, indent=2, default=str))
            else:
                _print_entries(rows)
                print("\n共 %d 条（· 种子  ◆ 本机通用  ★ 本课题）" % len(rows))
        elif a == "search":
            rows = search(project, args.query, args.kind, diverse=args.diverse)
            if args.json:
                print(json.dumps([{k: v for k, v in e.items() if k != "_body"} for e in rows], ensure_ascii=False, indent=2, default=str))
            else:
                _print_entries(rows) if rows else print("没有命中。库里没有不代表没有办法：请去外部检索，学到的新套路用 rh playbook add 记下")
        elif a == "show":
            e = get(project, args.id)
            print(Path(e["_path"]).read_text(encoding="utf-8"))
        elif a == "lenses":
            for fam, rows in lenses(project).items():
                print("## " + fam)
                for e in rows:
                    print("  - %-40s %s" % (e["id"], e.get("title")))
        elif a == "coverage":
            if not project:
                raise RHError("请在课题目录内运行")
            cov = coverage(project)
            for f in cov["families"]:
                print("%s %-16s %s" % ("✅" if f["used"] else "⬜", f["family"], ", ".join(f["used"]) or "未用"))
            if cov["unknown_lenses"]:
                print("库中没有的镜头：" + ", ".join(cov["unknown_lenses"]))
        elif a == "add":
            if not project:
                raise RHError("请在课题目录内运行")
            body = Path(args.body_file).read_text(encoding="utf-8")
            meta = add(project, args.title, args.kind, [t.strip() for t in args.tags.split(",") if t.strip()], body,
                       scope=args.scope, sources=[{"ref": s} for s in args.source], cost=args.cost, eid=args.id)
            print("%s 已加入%s库（状态 needs_check）" % (meta["id"], "本机通用" if args.scope == "general" else "本课题"))
        elif a == "promote":
            meta = promote(project, args.id)
            print("%s 已升级到本机通用库" % meta["id"])
        elif a == "lint":
            problems = lint(project, args.layer or ("seed", "pack"))
            print("\n".join(problems) if problems else "✅ playbook 条目格式与领域词检查通过")
            return 1 if problems else 0
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


def pack_main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="rh pack", description="领域包：把领域专属的镜头、出处、资料装进本课题")
    s = p.add_subparsers(dest="action", required=True)
    s.add_parser("list")
    s.add_parser("show").add_argument("name")
    s.add_parser("apply", help="装入本课题（复制条目与资料，合并出处白名单；不覆盖已改动的文件）").add_argument("name")
    s.add_parser("applied", help="本课题已装的领域包")
    args = p.parse_args(argv)
    try:
        if args.action == "list":
            for m in pack_manifests():
                print("%-24s %s — %s" % (Path(m["_dir"]).name, m.get("title", ""), m.get("description", "")))
        elif args.action == "show":
            m = pack(args.name)
            print(json.dumps({k: v for k, v in m.items() if k != "_dir"}, ensure_ascii=False, indent=2))
        elif args.action == "apply":
            rep = apply_pack(find_project(), args.name)
            print("已装入 %s：playbook %d 条，资料 %d 份，出处 %s" % (rep["pack"], len(rep["playbook"]), len(rep["docs"]),
                                                       ", ".join("%s+%d" % (k, len(v)) for k, v in rep["venues"].items()) or "无变化"))
        elif args.action == "applied":
            for k, v in applied(find_project()).items():
                print("%-24s %s" % (k, v.get("applied_at")))
    except RHError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0
