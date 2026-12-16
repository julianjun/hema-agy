"""Build a new snapshot from active readers, never by copying the working directory."""
from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path

from rh import (cards, constraints, consult, datachecks, findings, gradients, ledger,
                looks, notes, outline, playbook, records, webresearch)
from rh.lit import search
from rh.dashboard.server import Views
from rh.util import read_doc, read_json, write_doc, write_json
from .corpus import checked

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "reviewed.json"
# Everything a reader needs leaves the server except data: per-case images, per-sample tables,
# weights and raw files. Aggregate charts and tables go out without a manual allow-list;
# reviewed.json can still force one in. What stays behind is listed with the reason.
LIMITS = {".png": 5 << 20, ".csv": 2 << 20, ".tsv": 2 << 20}
PER_SAMPLE = {"path", "file", "filename", "file_name", "image", "image_path", "img", "img_path", "patient",
              "patient_id", "case", "case_id", "slide", "slide_id", "crop", "crop_id", "sample_id", "cell_id", "uid"}
MEDIA_NAME = re.compile(r"(?i)(?:case|crop|montage|gallery|patch|tile|mask|thumb|example|raw)")
MENTION = re.compile(r"scratch/([^\s)\]`'\"<>]+\.(?:md|json))")


def aggregate(path):
    """None when the file is an aggregate chart or table, otherwise the reason it stays local."""
    limit = LIMITS.get(path.suffix.lower())
    if not limit:
        return "不是汇总图或汇总表"
    if path.stat().st_size > limit:
        return "超过 %d MB" % (limit >> 20)
    if path.suffix.lower() == ".png":
        return "文件名像病例图、裁图或示例图" if MEDIA_NAME.search(path.stem) else None
    with path.open(encoding="utf-8", errors="replace") as fh:
        head = fh.readline()
        rows = sum(1 for _ in fh)
    columns = {c.strip().strip('"').casefold() for c in re.split(r"[,\t]", head)}
    if columns & PER_SAMPLE:
        return "含逐样本列：" + "、".join(sorted(columns & PER_SAMPLE))
    return "超过 5000 行，像逐样本表" if rows > 5000 else None


def mentioned(p, body):
    """Project notes a plan points to (scratch/*.md|json), small and inside the project."""
    out = []
    for name in dict.fromkeys(MENTION.findall(body)):
        try:
            path = regular(p, Path("scratch") / name)
        except ValueError:
            continue
        if path.stat().st_size <= (1 << 20 if path.suffix == ".md" else 256 << 10) and "recycle" not in path.parts:
            out.append(name)
    return out


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def only(row, fields):
    return {k: row[k] for k in fields.split() if k in row}


def regular(base, rel):
    path = base / rel
    if path.resolve() != path or not path.is_relative_to(base) or not path.is_file():
        raise ValueError("文件缺失或路径不安全 " + str(rel))
    return path


def copy(path, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, target)


def plain(row):
    return {k: v for k, v in row.items() if not k.startswith("_")}


def write_records(p, out, tasks):
    board = findings.board(p)
    shown = board["findings"] + board["folded"] + board["pains"]
    visible = {r["id"] for r in shown}
    write_json(out / "context/focus.json", [plain(r) for r in shown])
    withdrawn = []
    requests = {}
    active = {e["id"] for e in ledger.list_exps(p)}
    index = outline._index(p)
    for kind in records.KINDS:
        for row in tasks if kind == "task" else records.list_records(p, kind):
            rid = row["id"]
            if kind in ("finding", "pain") and rid not in visible:
                continue
            if records.kind_of(rid) != kind or row["status"] == "malformed":
                raise ValueError("记录不可读 " + rid)
            data = plain(row)
            body = ""
            if row.get("_withdrawn"):
                withdrawn.append(rid)
                data = only(row, "id title status created updated")
                data["dispatch"] = only(row.get("dispatch", {}), "is_dispatch mode root prompt note_id")
                # Older lines keep their questions in the outline rather than a mainline
                # frame. Preserve what the overview shows, without restoring any runs.
                if data["dispatch"].get("is_dispatch"):
                    source = outline._source(row, index)
                    if source.get("branches"):
                        questions = [dict(only(b, "key question"), scope="open", contrast="只保留原问题")
                                     for b in source["branches"]]
                        requests[rid] = {"outline": dict(only(source, "root goal"), branches=questions)}
                body = "只保留原问题。原方案和交付已退出活动记录。\n"
            elif row.get("dispatch"):
                # The current plan log has source URLs, excerpts and review feedback.
                body = read_doc(regular(p, row["_path"]))[1]
                for filename in mentioned(p, body):
                    copy(regular(p, "scratch/" + filename), out / "materials" / filename)
                if not outline._formal(row) and not row["dispatch"].get("frame"):
                    source = outline._source(row, index)
                    if source:
                        requests[rid] = {"outline": source}
            elif kind != "task" or rid in ("T033", "T034"):
                body = read_doc(regular(p, row["_path"]))[1]
            if kind == "task" and not row.get("_withdrawn"):
                links = index.get(rid, {}).get("links", {})
                if links:
                    requests.setdefault(rid, {})["links"] = {k: v for k, v in links.items() if k in active}
            write_doc(records.record_dir(out, kind) / (rid + ".md"), data, body)
    write_json(out / "context/withdrawn.json", withdrawn)
    write_json(out / "research/requests.json", requests)
    return withdrawn


def publish_asset(out, eid, path, shared, *, infra):
    # Keep stable paths for main reports. Preparation runs can link to identical files.
    key = (path.name, digest(path))
    if infra and key in shared:
        return shared[key]
    relative = "experiments/" + eid + "/" + path.name
    if (out / relative).exists():
        relative = "experiments/" + eid + "/run-" + path.name
    copy(path, out / relative)
    shared.setdefault(key, relative)
    return relative


def experiment(p, out, e, reviewed, live, withheld, shared):
    eid = e["id"]
    h = ledger.human_view(p, e)
    target = out / "experiments" / eid
    row = only(e, "id title kind hypothesis baseline compare_to status command params owner "
               "task question_ref expectation lens tags created started ended exit_code updated")
    row["git"] = only(e.get("git") or {}, "commit branch dirty")
    row["dataset"] = only(e.get("dataset") or {}, "name version")
    row["metrics"] = only(e.get("metrics") or {}, "overall")
    # Slice labels can be individual cases. Only registered aggregate tables leave the server.
    if (e.get("metrics") or {}).get("slices") == {}:
        row["metrics"]["slices"] = {}
    row["human_digest"] = only(h, "category why_human how_brief guardrails takeaway headline_metrics display")
    row["human_digest"]["display"].pop("report", None)
    row["purpose"] = h["why_human"]
    if e.get("conclusion"):
        row["conclusion"] = only(e["conclusion"], "verdict at by observed attribution text next")
    original = Path(e["_dir"])
    edits = read_json(p / original / "reader.json", {}) or {}
    if edits:
        write_json(target / "reader.json", only(edits, "why_human how_brief guardrails takeaway title no_chart off_home"))
        if "title" in edits:
            row["title"] = edits["title"] or eid
        if "takeaway" in edits and row.get("conclusion"):
            row["conclusion"] = only(row["conclusion"], "verdict at by")
    if h["no_chart"]:
        row["metrics"] = {}
    row["config_snapshot"] = []
    for f in e.get("config_snapshot") or []:
        name = f.get("snapshot", "")
        if re.fullmatch(r"config/[\w.-]+\.(?:json|yaml|yml|toml)", name):
            copy(regular(p, original / name), target / name)
            row["config_snapshot"].append(only(f, "snapshot source"))
    if (p / original / "fingerprints.json").is_file():
        stamps = read_json(regular(p, original / "fingerprints.json"))
        write_json(target / "fingerprints.json", {k: v for k, v in stamps.items()
                   if k.startswith(("src/", "scripts/", "configs/"))
                   and re.fullmatch("[a-f0-9]{64}", str(v))})
    assets = {"figures": [], "tables": [], "badcases": []}
    for category in ("figures", "tables"):
        for name in h[category]:
            rel = Path(name)
            why = None
            try:
                path = regular(p, name)
            except ValueError:
                path, why = None, "路径不安全或文件缺失"
            if not why and (len(rel.parts) != 3 or str(rel.parent) not in live):
                why = "不在活动实验目录的顶层"
            if not why and not (name in reviewed.get(eid, {}) and digest(path) == reviewed[eid][name]
                                and rel.suffix in (".png", ".csv", ".tsv")):
                why = aggregate(path)
            if why:
                withheld.append({"exp": eid, "file": rel.name, "category": category, "reason": why})
                continue
            relative = publish_asset(out, eid, path, shared, infra=h["category"] == "infra")
            assets[category].append(relative)
    row["artifacts"] = assets
    write_json(target / "meta.json", row)
    return row


def knowledge(p, out):
    lit = out / "research/lit"
    for name in ("library.json", "inbox.json", "venue_policy.json", "cards.json",
                 "transfer-audit.tsv", "transfer-review.md", "transfer-index.html",
                 "PRACTICES.md", "DOMAIN_TAKEAWAYS.md", "DOUBTS.md", "READING_LIST.md"):
        rel = "research/lit/" + name
        if (p / rel).exists():
            copy(regular(p, rel), lit / name)
        elif name in ("library.json", "inbox.json", "cards.json"):
            write_json(lit / name, [])
    for row in webresearch.list_packets(p):
        if not re.fullmatch(r"WR-\d+", row["id"]):
            raise ValueError("网页调研编号有误")
        folder = webresearch.web_root(out) / Path(row["dir"]).name
        write_json(folder / "packet.json", only(row, "id mode title created status idea papers venues years "
                   "by replied parsed_papers parsed_rows ingested n_papers verified unverified verify_pending "
                   "cards_created source_review triage_counts active_cards"))
        for name in ("PROMPT.md", "FULL_PROMPT.md", "README.md", "SUSPECTS.md", "reply.md"):
            rel = Path(row["dir"]) / name
            if (p / rel).is_file():
                copy(regular(p, rel), folder / name)
    for log in search.list_logs(p):
        for name in ("log.md", "results.jsonl"):
            rel = Path(log["_dir"]) / name
            if (p / rel).exists():
                copy(regular(p, rel), out / rel)
    for link in read_json(lit / "cards.json"):
        slug = link["id"].removeprefix("CARD:")
        if not re.fullmatch(r"[\w-]+", slug):
            raise ValueError(slug)
        meta, body = read_doc(cards.card_path(slug))
        meta["projects"] = ["."]
        write_doc(out / "cards" / (slug + ".md"), meta, body)
    for path in sorted((p / "research/playbook").glob("*.md")):
        copy(regular(p, path.relative_to(p)), out / path.relative_to(p))
    write_json(out / "context/packs.json", playbook.applied(p))
    archive = p / ".research/knowledge/atlas/methods-2021-2026"
    if not archive.is_dir():
        return
    for name in ("audit.md", "sample-evidence.csv", "coverage.csv", "by-edition.csv", "edition-decisions.csv",
                 "exceptions.csv", "selectivity.csv", "conflicting.csv", "unconfirmed.csv", "winners.csv"):
        copy(regular(archive.resolve(), name), out / "context/venue-audit" / name)


def resources(p, out, data):
    checks = datachecks.find(p, "", base=data)["checks"]
    write_json(out / "context/data-checks.json", checks)
    # A new project has no dataset catalog. Do not import another project's data.
    if not (p / "scratch/dataset-atlas/v2/catalog.json").exists():
        write_json(out / "context/datasets.json", [])
        return
    guide = regular(data, "README.md").read_text(encoding="utf-8")
    start = guide.index("## 当前有哪些数据")
    end = guide.index("## 复用已有数据", start)
    (out / "context/data-guide.md").write_text(
        "# 共享数据目录说明节选\n\n目录名相对服务器数据根目录。现行协议见对应轮次。\n\n" + guide[start:end],
        encoding="utf-8")
    registry = read_json(regular(data, "_cell_crops/v1/registry.json"))
    fields = ("dataset aliases source status rows default_rows unique_pixel_crops images_referenced patients "
              "cases labelled_cell_rows mask_rows labels min_side max_side annotation_targets manifest_sha256 "
              "quality_flags failures variants reason")
    catalog = only(registry, "created protocol_version totals validation_status")
    catalog["datasets"] = [only(r, fields) for r in registry["datasets"]]
    write_json(out / "context/crop-registry.json", catalog)
    entries = read_json(regular(p, "scratch/dataset-atlas/v2/catalog.json"))
    fields = ("name role tissue form native derived group trust scale res lead clinical labels crop risk "
              "release license linkLabel link id url extra bloom red names counts")
    write_json(out / "context/datasets.json", [only(r, fields) for r in entries])


def feedback(p, out, tasks, exps):
    handoffs = [only(h, "id tier persona model effort access purpose task caller status started duration_sec "
                     "scope_violations") for h in Views(p).handoffs() if not h.get("task") or h["task"] in tasks]
    write_json(out / "context/handoffs.json", handoffs)
    packets = [c for c in consult.list_consults(p) if c["task"] in tasks]
    for packet in packets:
        cid = packet["id"]
        folder = consult.root(out) / cid
        source = consult.find(p, cid)
        write_json(folder / "consult.json", {k: v for k, v in packet.items()
                   if k not in ("dir", "review", "parsed", "issues", "followups", "first_review")})
        if packet.get("review"):
            write_json(folder / "review.json", packet["review"])
        detail = consult.detail(p, cid)
        (folder / "PROMPT.md").write_text(detail["prompt"], encoding="utf-8")
        # The whole relay stays readable: follow-ups, review letters sent back, first-round reviews.
        for f in sorted(source.iterdir()):
            if re.fullmatch(r"(?:FOLLOWUP|RETURN)-\d+\.md|review-\d+\.json", f.name):
                copy(regular(p, f.relative_to(p)), folder / f.name)
        for name in packet.get("replies", []):
            if not re.fullmatch(r"\d+\.md", name):
                raise ValueError("顾问回贴路径异常")
            copy(regular(p, source.relative_to(p) / "replies" / name), folder / "replies" / name)
    hints = gradients.entries(p, exps=exps, tasks=list(tasks.values()), packets=packets)
    write_json(out / "context/gradients.json", hints)
    for row in hints:
        if re.fullmatch(r"G\d+", row["id"]):
            write_json(out / "research/gradients" / (row["id"] + ".json"), row)
    for row in looks.list_looks(p):
        if re.fullmatch(r"LOOK-\d+", row["id"]):
            write_json(looks.root(out) / (row["id"] + ".json"), dict(row, figure=""))


def build(project, out, data):
    p = project.resolve()
    if not (p / ".research/project.json").is_file() or (p / "snapshot").exists():
        raise ValueError("需要本机原始课题")
    tasks = records.list_records(p, "task")
    exps = ledger.list_exps(p)
    withdrawn = write_records(p, out, tasks)
    live = {r["id"]: r for r in tasks if r["id"] not in withdrawn}
    for name in ("project.md", "DIRECTION.md", "shared.md", "CONSTRAINTS.md"):
        if name == "DIRECTION.md" and not (p / "research" / name).exists():
            continue
        dst = "charter.md" if name == "project.md" else name
        copy(regular(p, "research/" + name), out / "research" / dst)
    write_json(out / "research/constraints.json", constraints.active(p))
    write_json(out / "context/notes.json", [{k: v for k, v in n.items() if k != "history"}
                                             for n in notes.list_notes(p)])
    write_json(out / "context/project.json", only(read_json(p / ".research/project.json"),
                                                   "name created rh_version confirm_batches"))
    reviewed = read_json(REVIEWED)
    active_dirs = {e["_dir"] for e in exps}
    withheld = []
    shared = {}
    ordered = sorted(exps, key=lambda e: ledger.infer_category(e) == "infra")
    for e in ordered:
        experiment(p, out, e, reviewed, active_dirs, withheld, shared)
    write_json(out / "context/withheld.json", withheld)
    feedback(p, out, live, exps)
    knowledge(p, out)
    resources(p, out, data.resolve())
    for f in sorted(out.rglob("*")):
        if not f.is_file() or f.suffix == ".png":
            continue
        text = f.read_text(encoding="utf-8")
        if f != out / "context/notes.json":
            text = text.replace(str(p) + "/", "").replace(str(p), ".")
            text = text.replace(str(data), "$HEMA_DATA_ROOT").replace(str(Path.home()), "~")
            text = re.sub(r"/memory/[^/\s]+/conda_envs/DL", "$CONDA_PREFIX", text)
        if f.name == "reply.md":
            text = text.replace("../../../../misc/", "../../../../../misc/")
        try:
            checked(text)
        except ValueError as error:
            raise ValueError(str(f.relative_to(out))) from error
        f.write_text(text, encoding="utf-8")
