"""Check saved predictions locally. Print aggregate counts only. No training or inference."""
import argparse
import csv
import json
from pathlib import Path
from collections import Counter
import numpy as np
from sklearn.metrics import balanced_accuracy_score, f1_score, roc_auc_score
from PIL import Image


def table(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def archive(private, task):
    with np.load(private / (task + ".npz"), allow_pickle=False) as data:
        return {k: data[k] for k in data.files}


def compare(left, right, names):
    a, b = left, right
    assert np.array_equal(a["groups"], b["groups"])
    assert np.array_equal(a["y"], b["y"])
    gaps = []
    for i, j in names:
        gaps.append(float(np.abs(a[i] - b[j]).max()))
        assert np.equal(a[i].argmax(1), b[j].argmax(1)).all(), (i, j, gaps[-1])
    return gaps


def audit(directory, private):
    eid = directory.name.split("-")[:2]
    meta = json.loads((directory / "meta.json").read_text())
    assert meta["status"] == "succeeded" and meta["task"] == "T036"
    assert "-".join(eid) == meta["id"]
    data = private / meta["id"]
    rows = table(directory / "scores.csv")
    contrasts = table(directory / "contrasts.csv")
    groups = set(r["task"] for r in rows)
    for name in sorted(groups):
        datafile = archive(data, name)
        truth = datafile["y"]
        cases = datafile["groups"]
        task_rows = [r for r in rows if r["task"] == name]
        for r in task_rows:
            p = datafile[r["method"]]
            assert len(truth) == int(r["n"]) == len(p)
            assert len(set(cases)) == int(r["groups"])
            assert np.isfinite(p).all() and np.allclose(p.sum(1), 1., atol=1e-5)
            y_hat = p.argmax(1)
            assert abs(100 * balanced_accuracy_score(truth, y_hat) - float(r["balanced_accuracy"])) < .00008
            assert abs(100 * f1_score(truth, y_hat, average="macro") - float(r["macro_F1"])) < .00008
            if r["AUROC"]:
                assert len(set(cases)) == len(truth)
                score = roc_auc_score(truth, p[:, 1]) if p.shape[1] == 2 else roc_auc_score(truth, p, multi_class="ovr")
                assert abs(score - float(r["AUROC"])) < 1e-7
        if name.endswith("_aux"):
            compare(datafile, archive(data, name[:-4]), [("cls", "cls")])
        d = {r["method"]: float(r["balanced_accuracy"]) for r in task_rows}
        for r in contrasts:
            if r["task"] != name:
                continue
            keys = r["contrast"].replace("(", "").replace(")", "").split(" - ")
            diff = sum(d[k] * sign for k, sign in zip(keys, [1, -1, -1, 1]))
            assert abs(diff - float(r["diff_pp"])) < .00012
    for r in contrasts:
        assert 0 <= float(r["p_centered"]) <= float(r["p_holm"]) <= 1
        assert int(r["bootstrap"]) == 1000 and float(r["low_pp"]) <= float(r["high_pp"])
    for item in table(directory / "errors.csv"):
        name = item["task"]
        p = archive(data, name)
        one, two = item["contrast"].split(" - ")
        a, b = [p[k].argmax(1) == p["y"] for k in (one, two)]
        for key, mask in [("gain", a & ~b), ("loss", b & ~a), ("both", a & b)]:
            assert int(item[key]) == mask.sum()
    # The local error crops are checked in place. Never export a path, case ID or pixel array.
    image_counts = Counter()
    for path in data.glob("*.png"):
        with Image.open(path) as f:
            assert f.mode == "RGB" and f.size == (224, 224)
            pixels = np.array(f)
            assert pixels.max() > pixels.min()
        image_counts[path.name.split("-")[-3]] += 1
    print(meta["id"], "score rows", len(rows), "paired differences", len(contrasts),
          "local example counts", dict(image_counts), flush=True)
    return data, groups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("experiments", type=Path, nargs="+", help="approved active experiment directories")
    parser.add_argument("--private", type=Path, default=Path("scratch/t036-run"))
    args = parser.parse_args()
    active = {}
    for path in args.experiments:
        card = int(json.loads((path / "meta.json").read_text())["params"]["card"])
        assert card not in active
        active[card] = audit(path, args.private)

    def matched(i, j, tasks, fields):
        if not (i in active and j in active):
            return
        for task in tasks:
            a = archive(active[i][0], task)
            b = archive(active[j][0], task)
            print("matched", i, j, task, compare(a, b, fields), flush=True)

    matched(1, 4, ["five_ku", "five_wbc"], [("cls", "cls")])
    matched(1, 5, ["five_ku", "five_wbc"], [("cls", "cls"), ("patch", "patch")])
    matched(4, 5, ["bone"], [("cls", "cls")])
    matched(1, 7, ["five_wbc"], [])
    if 2 in active and 7 in active:
        matched(2, 7, sorted(active[7][1] - {"five_wbc"}), [])
    if 6 in active and 8 in active:
        matched(6, 8, sorted(active[6][1] & active[8][1]), [("cls_ab", "cls")])
    print("validated cards", sorted(active), flush=True)

if __name__ == "__main__":
    main()
