#!/usr/bin/env python3
"""Per-sample slice analysis across several models (stdlib only).

Finds slices where a model is reliably worse than on the rest of the data, flags slices where
>=2 models fail in the same direction (systematic pain points), and measures how much the
worst-case samples of different models overlap.

Input: one per-sample file per model (CSV with header, or JSONL), each row = one sample/case:
    id, <metric>, <attribute columns ...>

Example:
    python3 slice_report.py --input nnunet=preds/nnunet.csv --input swinunetr=preds/swin.csv \
        --metric dice --by lesion_volume_ml:bins=0,1,5,20 --by vendor --by site \
        --exp nnunet=EXP-003 --exp swinunetr=EXP-005 --out research/diagnosis/slices_dice.md
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import sys
from itertools import combinations
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

LOWER_BETTER = re.compile(r"loss|err|error|hd95|hd\b|hausdorff|assd|asd|ece|fpr|fnr|time|latency|mae|mse|rmse|nll|"
                          r"fid\b|lpips|wer|cer|brier", re.I)
NA = "NA"


# ─── loading ───────────────────────────────────────────────────────────────

def load_rows(path: Path) -> List[Dict[str, Any]]:
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() in (".jsonl", ".ndjson") or text.lstrip().startswith("{"):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        return data if isinstance(data, list) else data.get("samples", [])
    dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    return list(csv.DictReader(text.splitlines(), dialect=dialect))


def to_float(x: Any) -> Optional[float]:
    if x is None or isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


# ─── slicing ───────────────────────────────────────────────────────────────

def parse_by(spec: str) -> Dict[str, Any]:
    """`attr`, `attr:bins=0,1,5`, or `attr:q=4`."""
    attr, _, opt = spec.partition(":")
    out: Dict[str, Any] = {"attr": attr.strip(), "kind": "cat"}
    if opt.startswith("bins="):
        out["kind"] = "bins"
        out["edges"] = sorted(float(x) for x in opt[5:].split(",") if x.strip())
    elif opt.startswith("q="):
        out["kind"] = "quantile"
        out["q"] = max(2, int(opt[2:]))
    elif opt:
        raise SystemExit("unknown --by option %r (use bins=… or q=…)" % opt)
    return out


def quantile_edges(values: Sequence[float], q: int) -> List[float]:
    v = sorted(values)
    if not v:
        return []
    edges = []
    for i in range(1, q):
        edges.append(v[min(len(v) - 1, int(round(i * (len(v) - 1) / q)))])
    return sorted(set(edges))


def fmt_num(x: float) -> str:
    return ("%g" % x) if abs(x) < 1e6 else ("%.3g" % x)


def bin_label(v: Optional[float], edges: Sequence[float]) -> str:
    if v is None:
        return NA
    if not edges or v < edges[0]:
        return "<%s" % fmt_num(edges[0]) if edges else NA
    for lo, hi in zip(edges, edges[1:]):
        if lo <= v < hi:
            return "[%s,%s)" % (fmt_num(lo), fmt_num(hi))
    return "≥%s" % fmt_num(edges[-1])


def bin_order(label: str, edges: Sequence[float]) -> float:
    if label == NA:
        return float("inf")
    if label.startswith("<"):
        return -float("inf")
    if label.startswith("≥"):
        return edges[-1] if edges else 0.0
    m = re.match(r"\[([^,]+),", label)
    return float(m.group(1)) if m else 0.0


# ─── statistics ────────────────────────────────────────────────────────────

def mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def gap_ci(a: Sequence[float], b: Sequence[float], boot: int, rng: random.Random) -> Tuple[float, float]:
    """95% CI for mean(a) - mean(b): percentile bootstrap, or Welch normal approximation if boot == 0."""
    if len(a) < 2 or len(b) < 2:
        return (float("nan"), float("nan"))
    if boot <= 0:
        ma, mb = mean(a), mean(b)
        va = sum((x - ma) ** 2 for x in a) / (len(a) - 1)
        vb = sum((x - mb) ** 2 for x in b) / (len(b) - 1)
        se = math.sqrt(va / len(a) + vb / len(b))
        d = ma - mb
        return (d - 1.96 * se, d + 1.96 * se)
    diffs = []
    na, nb = len(a), len(b)
    for _ in range(boot):
        sa = sum(a[int(rng.random() * na)] for _ in range(na)) / na
        sb = sum(b[int(rng.random() * nb)] for _ in range(nb)) / nb
        diffs.append(sa - sb)
    diffs.sort()
    lo = diffs[max(0, int(0.025 * boot) - 1)]
    hi = diffs[min(boot - 1, int(math.ceil(0.975 * boot)) - 1)]
    return (lo, hi)


# ─── analysis ──────────────────────────────────────────────────────────────

def analyze(models: Dict[str, List[Dict[str, Any]]], metric: str, bys: List[Dict[str, Any]], id_col: str,
            lower_better: bool, min_n: int, boot: int, seed: int, worst_frac: float,
            min_gap: float) -> Dict[str, Any]:
    rng = random.Random(seed)
    sign = -1.0 if lower_better else 1.0  # sign * gap < 0  ⇔  worse
    clean: Dict[str, List[Dict[str, Any]]] = {}
    model_info: Dict[str, Any] = {}
    for name, rows in models.items():
        kept, dropped = [], 0
        for i, r in enumerate(rows):
            v = to_float(r.get(metric))
            if v is None:
                dropped += 1
                continue
            kept.append({"id": str(r.get(id_col, i)), "v": v, "row": r})
        clean[name] = kept
        model_info[name] = {"n": len(kept), "dropped": dropped, "mean": mean([k["v"] for k in kept])}
        if not kept:
            raise SystemExit("model %s: no numeric values for metric %r" % (name, metric))

    # bin edges are pooled over all models so that every model is cut the same way
    for b in bys:
        if b["kind"] == "quantile":
            pooled = [x for rows in clean.values() for k in rows for x in [to_float(k["row"].get(b["attr"]))] if x is not None]
            b["edges"] = quantile_edges(pooled, b["q"])

    def label(k: Dict[str, Any], b: Dict[str, Any]) -> str:
        raw = k["row"].get(b["attr"])
        if b["kind"] == "cat":
            return NA if raw in (None, "") else str(raw)
        return bin_label(to_float(raw), b["edges"])

    slices = []
    for b in bys:
        values = sorted({label(k, b) for rows in clean.values() for k in rows},
                        key=(lambda s: bin_order(s, b.get("edges") or [])) if b["kind"] != "cat" else (lambda s: (s == NA, s)))
        if all(v == NA for v in values):
            print("warning: attribute %r not found in any input" % b["attr"], file=sys.stderr)
        for val in values:
            per = {}
            for name, rows in clean.items():
                ins = [k["v"] for k in rows if label(k, b) == val]
                rest = [k["v"] for k in rows if label(k, b) != val]
                if not ins:
                    continue
                g = mean(ins) - mean(rest) if rest else float("nan")
                lo, hi = gap_ci(ins, rest, boot, rng) if len(ins) >= min_n and rest else (float("nan"), float("nan"))
                # worse = the whole CI lies on the "bad" side of 0
                sig_worse = (not math.isnan(lo)) and (hi < 0 if not lower_better else lo > 0)
                per[name] = {"n": len(ins), "mean": mean(ins), "rest_mean": mean(rest) if rest else None,
                             "gap": g, "ci": [lo, hi], "low_n": len(ins) < min_n,
                             "worse": bool(sig_worse and abs(g) >= min_gap)}
            worse_models = [n for n, p in per.items() if p["worse"]]
            slices.append({"attr": b["attr"], "value": val, "per_model": per, "worse_models": worse_models,
                           "systematic": len(worse_models) >= 2 and len(clean) >= 2,
                           "low_n": all(p["low_n"] for p in per.values())})

    # worst-case overlap on shared ids
    worst: Dict[str, Any] = {"fraction": worst_frac, "sets": {}, "jaccard": {}, "common": []}
    ids_by_model = {n: {k["id"] for k in rows} for n, rows in clean.items()}
    shared = set.intersection(*ids_by_model.values()) if ids_by_model else set()
    if len(clean) >= 2 and shared:
        for name, rows in clean.items():
            rs = sorted((k for k in rows if k["id"] in shared), key=lambda k: sign * k["v"])
            kk = max(1, int(round(worst_frac * len(rs))))
            worst["sets"][name] = [k["id"] for k in rs[:kk]]
        for a, b in combinations(worst["sets"], 2):
            sa, sb = set(worst["sets"][a]), set(worst["sets"][b])
            worst["jaccard"]["%s|%s" % (a, b)] = len(sa & sb) / len(sa | sb) if sa | sb else 0.0
        worst["common"] = sorted(set.intersection(*(set(s) for s in worst["sets"].values())))
        worst["shared_ids"] = len(shared)
        # chance level of Jaccard for two random subsets of size k out of N: ~ p/(2-p), p = k/N
        p = len(next(iter(worst["sets"].values()))) / len(shared)
        worst["chance_jaccard"] = p / (2 - p) if p < 2 else 1.0
    return {"metric": metric, "direction": "lower" if lower_better else "higher", "min_n": min_n,
            "boot": boot, "models": model_info, "slices": slices, "worst": worst}


def suggestions(rep: Dict[str, Any], exps: Dict[str, str]) -> List[str]:
    out = []
    for s in rep["slices"]:
        if not s["systematic"]:
            continue
        eff = "; ".join("%s %+.3g [%.3g,%.3g] (n=%d)" % (n, p["gap"], p["ci"][0], p["ci"][1], p["n"])
                        for n, p in s["per_model"].items() if n in s["worse_models"])
        ex = ",".join(exps[n] for n in s["worse_models"] if n in exps)
        out.append("rh obs new --title %s --baselines %s%s --slice %s --metric %s --effect %s --systematic --confidence medium"
                   % (_q("%s=%s 上 %s 系统性%s" % (s["attr"], s["value"], rep["metric"], "偏低" if rep["direction"] == "higher" else "偏高")),
                      ",".join(s["worse_models"]), (" --exps " + ex) if ex else "", _q("%s=%s" % (s["attr"], s["value"])),
                      rep["metric"], _q("slice-vs-rest gap: " + eff)))
    return out


def _q(s: str) -> str:
    return "'" + s.replace("'", "'\"'\"'") + "'"


# ─── rendering ─────────────────────────────────────────────────────────────

def render_md(rep: Dict[str, Any], sugg: List[str]) -> str:
    names = list(rep["models"])
    L = ["# 切片诊断：%s（%s）" % (rep["metric"], "越高越好" if rep["direction"] == "higher" else "越低越好"), ""]
    L.append("| 模型 | n | 均值 | 丢弃(非数值) |")
    L.append("|---|---|---|---|")
    for n, m in rep["models"].items():
        L.append("| %s | %d | %.4g | %d |" % (n, m["n"], m["mean"], m["dropped"]))
    L += ["", "gap = 切片均值 − 其余样本均值；95%% CI：%s；样本数 < %d 的切片不做显著性判断。" %
          ("bootstrap×%d" % rep["boot"] if rep["boot"] else "Welch 正态近似", rep["min_n"]),
          "🔴 = 该模型在此切片显著更差；**系统性** = ≥2 个模型同向显著更差。", ""]
    by_attr: Dict[str, List[Dict[str, Any]]] = {}
    for s in rep["slices"]:
        by_attr.setdefault(s["attr"], []).append(s)
    for attr, ss in by_attr.items():
        L += ["## 按 `%s` 切片" % attr, ""]
        L.append("| 切片 | " + " | ".join("%s n / 均值 / gap [CI]" % n for n in names) + " | 判定 |")
        L.append("|---|" + "---|" * len(names) + "---|")
        for s in ss:
            cells = []
            for n in names:
                p = s["per_model"].get(n)
                if not p:
                    cells.append("—")
                    continue
                ci = "" if math.isnan(p["ci"][0]) else " [%.3g, %.3g]" % tuple(p["ci"])
                cells.append("%s%d / %.3g / %+.3g%s" % ("🔴 " if p["worse"] else "", p["n"], p["mean"], p["gap"], ci))
            verdict = "**系统性**" if s["systematic"] else ("样本少" if s["low_n"] else "")
            L.append("| %s | %s | %s |" % (s["value"], " | ".join(cells), verdict))
        L.append("")
    w = rep["worst"]
    if w.get("sets"):
        L += ["## 最差样本重叠（各模型最差 %.0f%%，共享样本 %d 个）" % (100 * w["fraction"], w["shared_ids"]), ""]
        for pair, j in w["jaccard"].items():
            L.append("- %s：Jaccard = %.2f（随机水平约 %.2f）" % (pair.replace("|", " vs "), j, w["chance_jaccard"]))
        L.append("- 所有模型共同的最差样本（%d 个）：%s" % (len(w["common"]), ", ".join(w["common"][:30]) +
                                                   (" …" if len(w["common"]) > 30 else "")))
        L += ["", "> 重叠显著高于随机水平 → 困难来自数据本身（共同失败），值得逐例看图找共同属性；",
              "> 接近随机 → 失败更可能是各方法特有的，别急着下“系统性痛点”的结论。", ""]
    if sugg:
        L += ["## 建议登记的现象（先人工看图确认，再执行）", "", "```bash"] + sugg + ["```", ""]
    else:
        L += ["## 没有发现系统性切片", "", "- 检查切片属性是否覆盖了关键因素（见 references/slicing_guide.md）；",
              "- 或者看最差样本重叠：共同最差样本里可能藏着尚未被编码成属性的因素。", ""]
    L.append("> 注意：多个切片同时检验存在多重比较问题，这里的“显著”只用于**生成假设**；结论需要探针实验验证。")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", action="append", required=True, metavar="NAME=PATH", help="per-sample results of one model")
    ap.add_argument("--metric", required=True)
    ap.add_argument("--by", action="append", default=[], metavar="ATTR[:bins=a,b,c|:q=4]")
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--exp", action="append", default=[], metavar="NAME=EXP-ID", help="link a model to its ledger experiment")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--lower-better", action="store_true")
    g.add_argument("--higher-better", action="store_true")
    ap.add_argument("--min-n", type=int, default=10)
    ap.add_argument("--min-gap", type=float, default=0.0, help="ignore significant gaps smaller than this (absolute)")
    ap.add_argument("--boot", type=int, default=1000, help="bootstrap resamples (0 = normal approximation)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--worst", type=float, default=0.1, help="fraction of worst samples per model for the overlap analysis")
    ap.add_argument("--out", help="write the markdown report here")
    ap.add_argument("--json", help="write the JSON report here")
    a = ap.parse_args(argv)

    models: Dict[str, List[Dict[str, Any]]] = {}
    for spec in a.input:
        name, sep, path = spec.partition("=")
        if not sep:
            ap.error("--input must be NAME=PATH")
        models[name] = load_rows(Path(path))
    exps = dict(s.partition("=")[::2] for s in a.exp)
    lower = a.lower_better or (not a.higher_better and bool(LOWER_BETTER.search(a.metric)))
    total = sum(len(r) for r in models.values())
    boot = a.boot if total * max(1, len(a.by)) <= 200000 else 0
    if boot != a.boot:
        print("note: large input, using the normal approximation instead of bootstrap", file=sys.stderr)
    rep = analyze(models, a.metric, [parse_by(b) for b in a.by], a.id_col, lower, a.min_n, boot, a.seed, a.worst, a.min_gap)
    sugg = suggestions(rep, exps)
    rep["suggestions"] = sugg
    md = render_md(rep, sugg)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(md, encoding="utf-8")
        print("wrote %s" % a.out)
    else:
        sys.stdout.write(md)
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
