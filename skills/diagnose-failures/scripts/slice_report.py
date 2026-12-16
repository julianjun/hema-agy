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
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        rows = data.get("samples", [data]) if isinstance(data, dict) else data
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise SystemExit("JSON must contain sample objects")
        return rows
    if path.suffix.lower() in (".jsonl", ".ndjson") or text.lstrip().startswith("{"):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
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
            min_gap: float, binary: bool = False) -> Dict[str, Any]:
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
            if binary and v not in (0, 1):
                raise SystemExit("model %s: --binary requires values 0 or 1" % name)
            kept.append({"id": str(r.get(id_col, i)).strip(), "v": v, "row": r})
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

    indexed = {n: {k["id"]: k for k in rows} for n, rows in clean.items()}
    warnings = []
    for name, rows in clean.items():
        if len(indexed[name]) != len(rows) or any(not str(k["row"].get(id_col) or "").strip()
                                                   and k["row"].get(id_col) != 0 for k in rows):
            warnings.append("%s 缺失或重复样本 ID，不能以行号配对。请先按独立评测单位聚合。" % name)
    shared = set.intersection(*(set(ix) for ix in indexed.values())) if not warnings else set()
    same_pool = bool(shared) and all(len(ix) == len(shared) for ix in indexed.values())
    if not same_pool and len(clean) > 1:
        warnings.append("评测样本集合不一致。仅描述各自切片，共同失败必须在同一队列复核。")
    slices = []
    for b in bys:
        aligned = same_pool and all(len({label(ix[key], b) for ix in indexed.values()}) == 1 for key in shared)
        if same_pool and not aligned:
            warnings.append("%s 在不同模型下切片归属冲突，请检查元数据。" % b["attr"])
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
                lo, hi = gap_ci(ins, rest, boot, rng) if min(len(ins), len(rest)) >= min_n else (float("nan"), float("nan"))
                # worse = the whole CI lies on the "bad" side of 0
                sig_worse = (not math.isnan(lo)) and (hi < 0 if not lower_better else lo > 0)
                per[name] = {"n": len(ins), "mean": mean(ins), "rest_mean": mean(rest) if rest else None,
                             "gap": g, "ci": [lo, hi], "rest_n": len(rest), "low_n": min(len(ins), len(rest)) < min_n,
                             "worse": bool(sig_worse and abs(g) >= min_gap)}
            worse_models = [n for n, p in per.items() if p["worse"]]
            slices.append({"attr": b["attr"], "value": val, "per_model": per, "worse_models": worse_models,
                           "systematic": aligned and val != NA and len(worse_models) >= 2,
                           "aligned": aligned,
                           "low_n": all(p["low_n"] for p in per.values())})

    # worst-case overlap on shared ids
    worst: Dict[str, Any] = {"fraction": None if binary else worst_frac, "sets": {}, "jaccard": {},
                             "overlap": {}, "common": [], "binary": binary}
    review = {"shared": [], "disagreement": [], "controls": []}
    if shared:
        for name, rows in clean.items():
            rs = sorted((k for k in rows if k["id"] in shared), key=lambda k: sign * k["v"])
            if binary:
                error = 1 if lower_better else 0
                worst["sets"][name] = [k["id"] for k in rs if k["v"] == error]
                continue
            kk = max(1, int(round(worst_frac * len(rs))))
            threshold = sign * rs[kk-1]["v"]
            worst["sets"][name] = [k["id"] for k in rs if sign * k["v"] <= threshold]
            if len(worst["sets"][name]) > kk:
                warnings.append("%s 在尾部分位点有并列，已全部纳入。重叠比例仅供描述。" % name)
        for a, b in combinations(worst["sets"], 2):
            sa, sb = set(worst["sets"][a]), set(worst["sets"][b])
            pair = "%s|%s" % (a, b)
            worst["jaccard"][pair] = len(sa & sb) / len(sa | sb) if sa | sb else None
            worst["overlap"][pair] = {"observed": len(sa & sb), "a_only": len(sa - sb),
                                      "b_only": len(sb - sa), "neither": len(shared - (sa | sb)),
                                      "expected_if_independent": len(sa) * len(sb) / len(shared)}
        worst["common"] = sorted(set.intersection(*(set(s) for s in worst["sets"].values())))
        worst["shared_ids"] = len(shared)
        tails = {n: set(xs) for n, xs in worst["sets"].items()}
        union = set.union(*tails.values())
        common = set(worst["common"])
        # Stable examples, with values for every model. No claim of matching on unobserved factors.
        def quality(key):
            return [sign * ix[key]["v"] for ix in indexed.values()]

        def example(key):
            return {"id": key, "scores": {n: ix[key]["v"] for n, ix in indexed.items()}}

        review["shared"] = [example(k) for k in sorted(common, key=lambda k: (max(quality(k)), k))[:8]
                            if binary or all(len(v) < len(shared) for v in tails.values())]
        spread = lambda k: max(quality(k)) - min(quality(k))
        review["disagreement"] = [example(k) for k in sorted(union - common, key=lambda k: (-spread(k), k))[:8]]
        best = sorted(shared - union, key=lambda k: (-min(quality(k)), k))
        for s in slices:
            if not s["aligned"] or not s["worse_models"] or s["value"] == NA:
                continue
            b = next(b for b in bys if b["attr"] == s["attr"])
            ix = next(iter(indexed.values()))
            sample = [k for k in best if label(ix[k], b) == s["value"]][:3]
            if sample:
                review["controls"].append({"slice": s["attr"] + "=" + s["value"],
                                           "examples": [example(k) for k in sample]})
    return {"metric": metric, "direction": "lower" if lower_better else "higher", "min_n": min_n,
            "boot": boot, "models": model_info, "slices": slices, "worst": worst, "review": review, "warnings": warnings}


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
                      _q(",".join(s["worse_models"])), (" --exps " + ex) if ex else "", _q("%s=%s" % (s["attr"], s["value"])),
                      _q(rep["metric"]), _q("slice-vs-rest gap: " + eff)))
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
    L.extend("> " + msg for msg in rep["warnings"])
    if w.get("sets"):
        label = "错误" if w["binary"] else "尾部"
        desc = "按真实对错" if w["binary"] else "目标比例 %.1f%%，包含所有边界并列" % (100 * w["fraction"])
        L += ["## %s样本重叠（%s，共同可配对 %d 个）" % (label, desc, w["shared_ids"]), ""]
        L.append("- 各组实际数量 " + " / ".join("%s %d" % (n, len(xs)) for n, xs in w["sets"].items()))
        for pair, j in w["jaccard"].items():
            c = w["overlap"][pair]
            L.append("- %s：共同 %d，只有前者 %d，只有后者 %d，均未入选 %d。独立随机入选时预期共同 %.2f，Jaccard %s" %
                     (pair.replace("|", " vs "), c["observed"], c["a_only"], c["b_only"], c["neither"],
                      c["expected_if_independent"], "未定义（两组都为空）" if j is None else "%.3f" % j))
        L.append("- 独立随机入选仅作参照，没有控制类别、来源或难度，不提供因果或显著性结论。")
        L.append("- 全部模型共同的%s样本（%d 个）%s" % (label, len(w["common"]), ", ".join(w["common"][:30]) +
                                                   (" …" if len(w["common"]) > 30 else "")))
        def cases(xs):
            return "、".join("%s (%s)" % (x["id"], " / ".join("%s %.4g" % pair for pair in x["scores"].items()))
                            for x in xs) or "暂无可比样本"
        review = rep["review"]
        L += ["", "## 逐例复查（本地打开原样本、标注和输出）",
              "- " + label + "样本：" + cases(review["shared"]),
              "- 模型分歧：" + cases(review["disagreement"])]
        for group in review["controls"]:
            L.append("- %s 内相对成功的对照：%s" % (group["slice"], cases(group["examples"])))
        L += ["", "1. 逐例排查标签、划分、预处理、阈值与共享代码问题。重叠不能证明原因在数据。",
              "2. 在同一切片找成功反例，匹配场景和难度。哪个变量应该相同却不同？",
              "3. 给出机制与混杂两种解释。写出各自预测、最小负对照与停止条件，再让人选择。",
              "4. 行级区间假定样本独立。同人多行先按人聚合，多重探索后另取验证数据复核。", ""]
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
    ap.add_argument("--binary", action="store_true", help="0/1 correctness or error indicator. Use actual errors, not percentiles")
    ap.add_argument("--worst", type=float, default=0.1, help="fraction of worst samples per model for the overlap analysis")
    ap.add_argument("--out", help="write the markdown report here")
    ap.add_argument("--json", help="write the JSON report here")
    a = ap.parse_args(argv)
    if not 0 < a.worst < 1 or a.min_n < 2 or a.boot < 0:
        ap.error("要求 0 < --worst < 1，--min-n >= 2，--boot >= 0")

    models: Dict[str, List[Dict[str, Any]]] = {}
    for spec in a.input:
        name, sep, path = spec.partition("=")
        if not sep or not name or name in models:
            ap.error("--input must be NAME=PATH")
        models[name] = load_rows(Path(path))
    exps = dict(s.partition("=")[::2] for s in a.exp)
    if any(name not in models or not re.fullmatch(r"EXP-\d{3,}", eid) for name, eid in exps.items()):
        ap.error("--exp must link an input name to an EXP-xxx record")
    if a.binary and not (a.higher_better or a.lower_better):
        ap.error("--binary requires --higher-better for correctness or --lower-better for error")
    lower = a.lower_better or (not a.higher_better and bool(LOWER_BETTER.search(a.metric)))
    total = sum(len(r) for r in models.values())
    boot = a.boot if total * max(1, len(a.by)) <= 200000 else 0
    if boot != a.boot:
        print("note: large input, using the normal approximation instead of bootstrap", file=sys.stderr)
    rep = analyze(models, a.metric, [parse_by(b) for b in a.by], a.id_col, lower, a.min_n, boot, a.seed, a.worst, a.min_gap, binary=a.binary)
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
        def finite(obj):
            if isinstance(obj, dict):
                return {k: finite(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [finite(v) for v in obj]
            return None if isinstance(obj, float) and not math.isfinite(obj) else obj
        Path(a.json).write_text(json.dumps(finite(rep), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
