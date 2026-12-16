"""Summarize grouped evidence and build a local-only index of the error crops."""
import argparse
import csv
from html import escape
import json
from pathlib import Path

import numpy as np


def read_rows(name):
    with name.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def diagnostics(d):
    # checks.csv also contains source filenames. Build a separate aggregate-only table.
    checks = read_rows(d / "checks.csv")
    data = [{k: v for k, v in row.items() if k not in ("file", "digest")} for row in checks if row["task"] != "code"]
    file = d / "diagnostics.csv"
    with file.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def local_index(d):
    meta = json.loads((d / "meta.json").read_text())
    directory = Path("scratch/t036-run") / meta["id"]
    page = ['''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{max-width:1150px;margin:40px auto;padding:0 4%;font:16px/1.55 sans-serif;background:#f7f9fc;color:#173049}
details{border:1px solid #cddce8;border-radius:10px;background:white;margin:14px 0;padding:18px}
summary{cursor:pointer;font-size:19px;font-weight:700}div{display:flex;flex-wrap:wrap;gap:14px}
figure{margin:0;width:180px}img{width:180px;border-radius:6px}figcaption{font-size:13px;word-break:break-word}
h3{font-size:16px;color:#116858}table{border-collapse:collapse}td,th{border-bottom:1px solid #eee;padding:4px 20px}
</style>''', '<h1>' + escape(meta["title"]) + '</h1>',
            '<p>仅限本地研究核查。每项主对照固定抽取每个方向至多五例，图中为模型所见的缩放后输入。病例任务只列诊断组合，不能用一张细胞图解释整位患者。</p>']
    classes = read_rows(d / "classes.csv")
    seen = set()
    mil = int(meta['params']['card']) in (6, 8)
    for item in read_rows(d / "errors.csv"):
        task = item["task"]
        if task.endswith("_aux") or task in seen:
            continue
        seen.add(task)
        pos, neg = item["contrast"].split(" - ")
        with np.load(directory / (task + ".npz"), allow_pickle=False) as ar:
            y = ar["y"]
            a, b = ar[pos].argmax(1), ar[neg].argmax(1)
        names = [r["label"] for r in classes if r["task"] == task and r["method"] == pos]
        page.append(f"<details><summary>{escape(task)}　{escape(pos)} 与 {escape(neg)}</summary>")
        for key, mask, title in [("gain", (a == y) & (b != y), "前者纠正"), ("loss", (a != y) & (b == y), "前者新增错误"),
                                 ("both", (a == y) & (b == y), "双方均正确")]:
            ids = np.flatnonzero(mask)
            assert len(ids) == int(item[key])
            page.append(f"<h3>{title} · {len(ids)}</h3><div>")
            pick = np.random.default_rng(42).choice(ids, min(5, len(ids)), replace=False)
            for rank, i in enumerate(pick):
                img = f"{task}-{key}-{rank}-{y[i]}.png"
                if not mil:
                    assert (directory / img).is_file()
                page.append('<figure>' + ('' if mil else f'<img loading="lazy" src="{img}" alt="核对图">') +
                            f'<figcaption>标注 {escape(names[y[i]])}<br>{escape(pos)} → {escape(names[a[i]])}<br>{escape(neg)} → {escape(names[b[i]])}</figcaption></figure>')
            page.append("</div>")
        page.append("</details>")
    (directory / "local-review.html").write_text("".join(page)+"</html>", encoding="utf-8")
    print(meta['id'], "local comparisons", len(seen))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directories", type=Path, nargs="+")
    for d in parser.parse_args().directories:
        diagnostics(d)
        local_index(d)
