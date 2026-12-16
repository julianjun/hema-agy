"""Dataset notes: one Markdown file per dataset, written by the assistants, decided by the researcher.

research/datasets/<slug>.md   notes (AI maintains: what it is, labels, quality, splits, versions)
research/datasets/_verdicts.json   the researcher's verdicts per task (human only):
    {"raabin": {"name": "Raabin-WBC", "aliases": ["raabin"],
                "tasks": {"分割": {"ok": false, "why": "掩膜只覆盖部分细胞", "at": "..."}}}}
runs/_samples/<slug>/         annotated sample images (local only, never pushed)
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

from .core import P, LabError, atomic_write, now, read_json, read_md, read_text, write_json

TEMPLATE = """---
name: {name}
aliases: {slug}
path: （服务器上的路径）
updated: {at}
---
# {name}

一句话：（这是什么数据、多大、来自哪里）

## 适合做什么
> 研究员的判断以看板「数据集」页为准（存放在 _verdicts.json），这里写 AI 的看法和依据。

- 分类：
- 分割：
- 检测：

## 基本情况
- 来源与许可：
- 规模：（图像数 / 病例数 / 类别数）
- 官方划分：（有没有 train/val/test；有没有病人或来源编号）
- 图像特点：（分辨率、设备、染色/模态）

## 标注质量（看过样图后写）
-

## 同行怎么用（Codex 查，作参考）
- 常见划分和指标：
- 作者报告的典型数值：（注明论文，参考，未本地验证；用来定实验卡的「正常应该看到」）

## 已知的坑和处理办法（按同行常见做法，写明局限）
-

## 查重
- 状态：未做 / 已做（日期、方法、结果）

## 处理过的版本
| 版本 | 路径 | 做了什么 | 当时为了什么（哪一轮） | 换用途时要注意 |
|---|---|---|---|---|

## 样图
本机 `runs/_samples/{slug}/`（带标注，不上传 GitHub）。
"""


def slug_of(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9一-鿿]+", "-", name.strip().lower()).strip("-")
    return s or "dataset"


def notes(p: P) -> List[Dict[str, Any]]:
    out = []
    verdicts = read_json(p.verdicts, {}) or {}
    if not p.datasets.is_dir():
        return out
    for f in sorted(p.datasets.glob("*.md")):
        if f.name.startswith("_") or f.name.upper() == "README.MD":
            continue
        meta, body = read_md(f)
        slug = f.stem
        one = ""
        m = re.search(r"一句话[:：]\s*(.+)", body)
        if m:
            one = m.group(1).strip()
        samples = sorted((p.runs / "_samples" / slug).glob("*")) if (p.runs / "_samples" / slug).is_dir() else []
        out.append({"slug": slug, "name": meta.get("name") or slug, "path": meta.get("path", ""),
                    "updated": meta.get("updated", ""), "one": one, "body": body,
                    "verdicts": (verdicts.get(slug) or {}).get("tasks", {}),
                    "samples": [s.name for s in samples if s.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")][:24]})
    return out


def new_note(p: P, name: str) -> Path:
    slug = slug_of(name)
    path = p.datasets / ("%s.md" % slug)
    if path.exists():
        raise LabError("已经有 %s 的笔记：%s" % (name, path.relative_to(p.root)))
    atomic_write(path, TEMPLATE.format(name=name, slug=slug, at=now()))
    return path


def set_verdict(p: P, slug: str, task: str, ok: bool, why: str, via: str) -> Dict[str, Any]:
    path = p.datasets / ("%s.md" % slug)
    if not path.is_file():
        raise LabError("没有这个数据集的笔记：%s（`lab data` 列出全部）" % slug)
    meta, _ = read_md(path)
    v = read_json(p.verdicts, {}) or {}
    entry = v.setdefault(slug, {"name": meta.get("name") or slug, "aliases": []})
    entry["name"] = meta.get("name") or slug
    aliases = [a.strip() for a in (meta.get("aliases") or "").split(",") if a.strip()]
    entry["aliases"] = sorted(set(entry.get("aliases", []) + aliases + [slug]))
    entry.setdefault("tasks", {})[task.strip()] = {"ok": ok, "why": why.strip(), "at": now(), "via": via}
    write_json(p.verdicts, v)
    return entry


def sample_path(p: P, slug: str, name: str) -> Path:
    base = (p.runs / "_samples" / slug).resolve()
    target = (base / name).resolve()
    if base not in target.parents or not target.is_file():
        raise LabError("没有这张样图。")
    return target
