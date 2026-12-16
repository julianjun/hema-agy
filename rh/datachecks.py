"""Project-local, scoped audit facts. Check small evidence files, never enumerate raw inputs."""
from __future__ import annotations

import os
import re
from pathlib import Path

from . import collection, records
from .planning import _json
from .util import RHError, file_lock, linked_source, now_iso, read_json, sha256_file, write_json

GUIDE = {
    "pair": "找线索 · 可在获准的开发材料上做同一对象配对、反事实与负对照。按可追溯单位描述，不推断独立泛化。",
    "split": "比较 · 只补查本次来源组合、分组隔离、划分交叉与标签覆盖。不能隔离的比较保留缺口，另列可解释的配对。",
    "confirm": "确认 · 按原协议核对独立实体、留出、同源与训练接触、重复和不确定性，证据强度服从课题约束。",
}


def path(project):
    return Path(project) / "research/data-checks.json"


def _load(project):
    target = path(project)
    if not target.exists():
        return {}
    entries = read_json(target)
    if not isinstance(entries, dict) or not all(
            isinstance(v, dict) and all(isinstance(v.get(k), str) for k in
                                        ("id", "name", "version", "scope", "group", "facts", "limit"))
            and isinstance(v.get("sources"), dict) and isinstance(v.get("manifests"), dict)
            and isinstance(v.get("aliases"), list) and all(isinstance(a, str) for a in v["aliases"])
            for v in entries.values()):
        raise RHError("请核对 research/data-checks.json")
    return entries


def _digest(project, filename, cache):
    if not isinstance(filename, str) or not filename.strip():
        raise RHError("请提供项目内的核查依据文件名")
    if filename not in cache:
        rel = Path(filename)
        roots = ("scratch", "research", "configs", "scripts", "experiments")
        if (not rel.parts or rel.parts[0] not in roots or any(p.startswith(".") for p in rel.parts)
                or rel.suffix.lower() not in (".csv", ".tsv", ".json", ".md", ".txt", ".log", ".py", ".yaml", ".yml")
                or (rel.parts[0] == "experiments" and not re.fullmatch(r"EXP-\d{3,}(-.+)?", rel.parts[1]))):
            raise RHError("核查来源应为项目内的依据、脚本或实验汇总文件")
        target = Path(project).resolve() / rel
        try:
            if (target.resolve() != target and not linked_source(Path(project), target)) or not target.is_file():
                raise RHError("核查依据缺失或含符号链接")
            if records.restricted_file(project, target):
                raise RHError("请使用活动的核查依据文件")
            cache[filename] = sha256_file(target, limit=16 * 1024 * 1024)
        except (OSError, RuntimeError) as exc:
            raise RHError("核查依据不可读") from exc
        if not cache[filename]:
            raise RHError("依据超过 16 MiB 或无法读取，请使用可复核的小型清单")
    return cache[filename]


def _manifest(base, name):
    """Read only explicitly named small manifests below a caller-supplied data root."""
    if not base or not isinstance(name, str):
        raise RHError("登记清单需显式指定 --base 和相对文件名")
    root = Path(base).resolve()
    rel = Path(name)
    if (rel.is_absolute() or any(part.startswith(".") for part in rel.parts)
            or rel.suffix.lower() not in (".csv", ".tsv", ".json", ".sums", ".xlsx", ".txt")):
        raise RHError("仅支持数据根目录下的小型清单")
    try:
        target = (root / rel).resolve()
        target.relative_to(root)
        if target.is_file():
            digest = sha256_file(target, limit=8 * 1024 * 1024)
            if digest:
                return digest
    except (ValueError, OSError, RuntimeError):
        pass
    raise RHError("清单缺失、越界或超过 8 MiB")


def record(project, filename, base=None):
    """Append immutable observations. Replaying an identical import is a no-op."""
    rows = _json(project, filename).get("checks")
    if not isinstance(rows, list) or not rows:
        raise RHError("请在 checks 数组中列出已有的核查记录")
    fields = ("id", "name", "version", "scope", "group", "facts", "limit")
    cache = {}
    with file_lock(Path(project) / ".research/locks/data-checks.lock"):
        data = _load(project)
        count = 0
        for item in rows:
            if (not isinstance(item, dict) or set(item) - set(fields) - {"aliases", "sources", "manifests"}
                    or not all(isinstance(item.get(k), str) and item[k].strip() for k in fields)
                    or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", item["id"])):
                raise RHError("每条需小写短名 id 和 name、version、scope、group、facts、limit")
            aliases, sources = item.get("aliases", []), item.get("sources")
            if (not isinstance(aliases, list) or not all(isinstance(a, str) and a.strip() for a in aliases)
                    or not isinstance(sources, list) or not sources):
                raise RHError("aliases 和 sources 须为列表，核查应有可复核的本地来源")
            row = dict(item, aliases=aliases, sources={p: _digest(project, p, cache) for p in sources})
            manifests = item.get("manifests", [])
            if not isinstance(manifests, list):
                raise RHError("manifests 须为清单相对路径列表")
            row["manifests"] = {p: _manifest(base, p) for p in manifests}
            key = row["id"]
            if key in data:
                if not all(data[key].get(k) == v for k, v in row.items()):
                    raise RHError("%s 已记录，版本、范围或依据改变时另取短名" % key)
                continue
            data[key] = dict(row, recorded=now_iso(), by=os.environ.get("RH_AGENT") or "ai")
            count += 1
        if count:
            write_json(path(project), data)
    return count


def _norm(text):
    return re.sub(r"[\W_]+", "", text.casefold().replace("+", "plus"))


def find(project, query="", use="pair", version=None, base=None):
    needle = _norm(query)
    checks, cache = [], {}
    for item in _load(project).values():
        names = [item["name"], item["id"], *item["aliases"]]
        if needle and not any(needle in _norm(n) for n in names):
            continue
        # Experiment-backed observations disappear with their evidence. Never look in the bin.
        exp_dirs = [Path(p).parts[1] for p in item["sources"] if re.match(r"^experiments/EXP-\d{3,}[^/]*/", p)]
        if any(collection.retained(project, d) or not (Path(project) / "experiments" / d).is_dir() for d in exp_dirs):
            continue
        result = dict(item)
        changed = []
        for filename, digest in item["sources"].items():
            try:
                if _digest(project, filename, cache) != digest:
                    changed.append(filename)
            except RHError:
                changed.append(filename)
        if base:
            for filename, digest in item["manifests"].items():
                try:
                    if _manifest(base, filename) != digest:
                        changed.append(filename)
                except RHError:
                    changed.append(filename)
        result["manifest_checked"] = bool(base and item["manifests"])
        result["changed"] = changed
        result["version_mismatch"] = bool(version and version != item["version"])
        if changed or result["version_mismatch"]:
            for k in ("group", "facts", "limit"):
                result.pop(k, None)
        checks.append(result)
    return {"guide": GUIDE[use], "checks": checks}


def render(data, compact=False):
    lines = [data["guide"], "只核对依据与指定清单，未扫描原件。确认发布、许可与范围相符才复用，变动只重查受影响项。"]
    if not data["checks"]:
        lines.append("未找到已有核查。按本次用途补最少的必要信息。")
    for c in data["checks"]:
        stale = c["changed"] or c["version_mismatch"]
        prefix = "待核" if stale else "记录"
        lines.append("[%s] %s · %s · %s · %s" % (prefix, c["name"], c["version"], c["scope"], c["id"]))
        if c["version_mismatch"]:
            lines.append("  版本不符，不沿用")
        if c["changed"]:
            lines.append("  依据改变或缺失，不沿用　" + "、".join(c["changed"]))
        if not stale and not compact:
            marker = "匹配" if c["manifest_checked"] else "未比对" if c["manifests"] else "未登记"
            lines += ["  发布清单　" + marker + "　" + "、".join(c["manifests"]),
                      "  分组　" + c["group"], "  已查　" + c["facts"], "  边界　" + c["limit"],
                      "  依据　" + "、".join(c["sources"])]
    return "\n".join(lines)
