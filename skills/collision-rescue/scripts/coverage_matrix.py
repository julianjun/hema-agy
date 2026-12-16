#!/usr/bin/env python3
"""Coverage matrix for idea collisions (stdlib only).

Input JSON:
{
  "title": "I001 vs. nearest work",
  "columns": ["broken assumption", "mechanism", {"key": "setting", "label": "3D multi-center"}],
  "rows": [
    {"name": "Ours (I001)", "ours": true, "cells": {"broken assumption": "yes", "mechanism": "yes", "setting": "yes"}},
    {"name": "Smith et al., CVPR 2025", "ref": "CARD:smith2025",
     "cells": {"mechanism": {"v": "partial", "evidence": "Sec. 3.2 uses a high-res branch for all pixels"}}}
  ]
}
Cell values: yes | partial | no | unknown (a missing cell is unknown). Evidence is required for any
non-unknown cell of a non-ours row — an unsupported "they already did it" is how ideas get killed by mistake.

Usage: python3 coverage_matrix.py matrix.json [--out report.md] [--json summary.json] [--strict]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

SYM = {"yes": "✅", "partial": "◐", "no": "❌", "unknown": "❓"}
ALIASES = {"y": "yes", "true": "yes", "1": "yes", "✓": "yes", "✅": "yes", "p": "partial", "half": "partial",
           "◐": "partial", "n": "no", "false": "no", "0": "no", "✗": "no", "❌": "no", "?": "unknown",
           "": "unknown", "na": "unknown", "❓": "unknown"}


def norm_cell(c: Any) -> Dict[str, str]:
    if isinstance(c, dict):
        v, ev, note = c.get("v", c.get("value", "unknown")), c.get("evidence", ""), c.get("note", "")
    else:
        v, ev, note = c, "", ""
    v = str(v if v is not None else "").strip().lower()
    v = ALIASES.get(v, v)
    if v not in SYM:
        raise SystemExit("invalid cell value %r (use yes/partial/no/unknown)" % v)
    return {"v": v, "evidence": str(ev or "").strip(), "note": str(note or "").strip()}


def analyze(spec: Dict[str, Any]) -> Dict[str, Any]:
    cols = [c if isinstance(c, dict) else {"key": c, "label": c} for c in spec.get("columns") or []]
    for c in cols:
        c.setdefault("label", c["key"])
    if not cols:
        raise SystemExit("matrix has no columns")
    rows = []
    for r in spec.get("rows") or []:
        cells = {c["key"]: norm_cell((r.get("cells") or {}).get(c["key"], "unknown")) for c in cols}
        rows.append({"name": r.get("name", "?"), "ref": r.get("ref", ""), "ours": bool(r.get("ours")), "cells": cells})
    ours = [r for r in rows if r["ours"]]
    if len(ours) != 1:
        raise SystemExit("exactly one row must have \"ours\": true")
    me = ours[0]
    others = [r for r in rows if not r["ours"]]
    claims = [c["key"] for c in cols if me["cells"][c["key"]]["v"] in ("yes", "partial")]

    warnings: List[str] = []
    for r in others:
        for c in cols:
            cell = r["cells"][c["key"]]
            if cell["v"] != "unknown" and not cell["evidence"]:
                warnings.append("%s / %s = %s 没有证据（写出原文章节或原句；否则改为 unknown）" % (r["name"], c["label"], cell["v"]))
    unknown = [(r["name"], c["label"]) for r in others for c in cols if r["cells"][c["key"]]["v"] == "unknown"]

    unique, contested, covered, unconfirmed = [], [], [], []
    for k in claims:
        vals = [r["cells"][k]["v"] for r in others]
        if "yes" in vals:
            covered.append(k)
        elif "partial" in vals:
            contested.append(k)
        elif "unknown" in vals:
            unconfirmed.append(k)  # looks unique only because nobody read the paper yet
        else:
            unique.append(k)
    full_cover = [r["name"] for r in others if claims and all(r["cells"][k]["v"] == "yes" for k in claims)]
    if full_cover:
        risk = "high"
    elif not unique:
        risk = "medium"  # nothing confirmed unique (unconfirmed claims do not count yet)
    else:
        risk = "low"
    label = {c["key"]: c["label"] for c in cols}
    return {"title": spec.get("title", "撞车覆盖矩阵"), "columns": cols, "rows": rows, "claims": claims,
            "unique": [label[k] for k in unique], "contested": [label[k] for k in contested],
            "covered": [label[k] for k in covered], "unconfirmed": [label[k] for k in unconfirmed], "full_cover": full_cover, "risk": risk,
            "warnings": warnings, "unknown": unknown}


def render(a: Dict[str, Any]) -> str:
    cols = a["columns"]
    L = ["# %s" % a["title"], "", "| 工作 | " + " | ".join(c["label"] for c in cols) + " |",
         "|---|" + "---|" * len(cols)]
    for r in a["rows"]:
        name = ("**%s**" % r["name"]) if r["ours"] else r["name"] + ((" (%s)" % r["ref"]) if r["ref"] else "")
        L.append("| %s | %s |" % (name, " | ".join(SYM[r["cells"][c["key"]]["v"]] for c in cols)))
    L += ["", "✅ 已覆盖 · ◐ 部分覆盖 · ❌ 未覆盖 · ❓ 未知（需读原文）", ""]
    ev = [(r["name"], c["label"], r["cells"][c["key"]]) for r in a["rows"] if not r["ours"] for c in cols
          if r["cells"][c["key"]]["evidence"] or r["cells"][c["key"]]["note"]]
    if ev:
        L += ["## 证据", ""]
        for name, col, cell in ev:
            L.append("- %s / %s（%s）：%s%s" % (name, col, cell["v"], cell["evidence"] or "—",
                                              ("；备注：" + cell["note"]) if cell["note"] else ""))
        L.append("")
    risk_txt = {"high": "🔴 高：存在覆盖我们全部主张的工作（%s）。先逐字核对；若确为等价工作，可判 ABANDON 并引用它；"
                        "否则把它当作新 Baseline，回到诊断。" % ", ".join(a["full_cover"]),
                "medium": "🟠 中：每个主张都被某篇工作覆盖或部分覆盖，但没有单篇全部覆盖。需要重新表述贡献的组合与因果链，"
                          "并用实验证明组合不是简单相加。",
                "low": "🟢 低：存在独有主张，差异化空间清楚。"}[a["risk"]]
    L += ["## 结论", "", "- 撞车风险：" + risk_txt,
          "- 独有主张（已逐篇确认）：" + ("、".join(a["unique"]) or "无"),
          "- 看似独有但未读原文确认：" + ("、".join(a["unconfirmed"]) or "无"),
          "- 部分重叠（需在论文中正面比较）：" + ("、".join(a["contested"]) or "无"),
          "- 已被覆盖（不能再当作贡献）：" + ("、".join(a["covered"]) or "无"), ""]
    if a["warnings"]:
        L += ["## ⚠️ 缺少证据的判断", ""] + ["- " + w for w in a["warnings"]] + [""]
    if a["unknown"]:
        L += ["## 待读原文确认（%d 格）" % len(a["unknown"]), ""]
        L += ["- %s / %s" % u for u in a["unknown"][:40]] + [""]
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("matrix", help="matrix JSON file ('-' for stdin)")
    ap.add_argument("--out")
    ap.add_argument("--json")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any judgement lacks evidence")
    a = ap.parse_args(argv)
    text = sys.stdin.read() if a.matrix == "-" else Path(a.matrix).read_text(encoding="utf-8")
    res = analyze(json.loads(text))
    md = render(res)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md, encoding="utf-8")
        print("wrote %s (risk=%s)" % (a.out, res["risk"]))
    else:
        sys.stdout.write(md)
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if (a.strict and res["warnings"]) else 0


if __name__ == "__main__":
    sys.exit(main())
