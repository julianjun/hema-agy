#!/usr/bin/env python3
"""Find exact and near-duplicate images, within and across splits.

    python3 tools/dedup.py /data/datasetA --out runs/_dedup/datasetA [--threshold 3]

Needs Pillow (pip install pillow).  Exact duplicates: file SHA-1 of decoded pixels.
Near duplicates: 64-bit difference hash (dHash) with Hamming distance <= threshold (max 3:
pairs are found through four 16-bit bands, so any pair within distance 3 shares a band).
The split of each file is guessed from its path (train / val / test folders); pairs that cross
splits are listed first, because train/test overlap is a hard line.  Reads only; deletes nothing.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
from collections import defaultdict
from pathlib import Path

EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}


def split_of(path: str) -> str:
    low = path.lower().replace("\\", "/")
    for name, keys in (("test", ("/test", "test/")), ("val", ("/val", "/valid")), ("train", ("/train", "train/"))):
        if any(k in low for k in keys):
            return name
    return "unknown"


def dhash(img, size: int = 8) -> int:
    g = img.convert("L").resize((size + 1, size))
    px = list(g.getdata())
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (1 if px[r * (size + 1) + c] > px[r * (size + 1) + c + 1] else 0)
    return bits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root")
    ap.add_argument("--out", required=True)
    ap.add_argument("--threshold", type=int, default=3, choices=[0, 1, 2, 3])
    a = ap.parse_args()
    try:
        from PIL import Image
    except ImportError:
        print("需要 Pillow：pip install pillow", file=sys.stderr)
        return 2
    files = [p for p in Path(a.root).rglob("*") if p.suffix.lower() in EXTS]
    exact = defaultdict(list)
    hashes = []
    for i, f in enumerate(files):
        try:
            with Image.open(f) as im:
                im.load()
                exact[hashlib.sha1(im.tobytes()).hexdigest()].append(str(f))
                hashes.append((dhash(im), str(f)))
        except Exception as exc:  # unreadable files are reported, not fatal
            print("读不了 %s：%s" % (f, exc), file=sys.stderr)
        if (i + 1) % 2000 == 0:
            print("已读 %d / %d" % (i + 1, len(files)), file=sys.stderr)
    near = []
    buckets = defaultdict(list)
    for h, f in hashes:
        for band in range(4):  # 4 × 16-bit bands: pairs within distance ≤ 3 share a band
            buckets[(band, (h >> (16 * band)) & 0xFFFF)].append((h, f))
    seen = set()
    for items in buckets.values():
        if len(items) > 500:
            continue
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                (h1, f1), (h2, f2) = items[i], items[j]
                key = (f1, f2) if f1 < f2 else (f2, f1)
                if key in seen:
                    continue
                d = bin(h1 ^ h2).count("1")
                if d <= a.threshold:
                    seen.add(key)
                    near.append((d, key[0], key[1]))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    crosses = lambda g: len({split_of(f) for f in g}) > 1  # noqa: E731
    groups = sorted((g for g in exact.values() if len(g) > 1), key=lambda g: not crosses(g))  # cross-split first
    with open(out / "exact.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["group", "file", "split", "cross_split"])
        for gi, g in enumerate(groups):
            for f in g:
                w.writerow([gi, f, split_of(f), int(crosses(g))])
    cross_near = 0
    with open(out / "near.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["distance", "file_a", "split_a", "file_b", "split_b", "cross_split"])
        for d, f1, f2 in sorted(near, key=lambda x: (split_of(x[1]) == split_of(x[2]), x[0])):
            cross = split_of(f1) != split_of(f2)
            cross_near += cross
            w.writerow([d, f1, split_of(f1), f2, split_of(f2), int(cross)])
    cross_exact = sum(1 for g in groups if crosses(g))
    summary = ("图像 %d 张；完全重复 %d 组（其中跨划分 %d 组）；近重复 %d 对（dHash 距离 ≤ %d，其中跨划分 %d 对）。"
               "明细：%s/exact.csv、near.csv" % (len(files), len(groups), cross_exact, len(near), a.threshold, cross_near, out))
    (out / "summary.txt").write_text(summary + "\n", encoding="utf-8")
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
