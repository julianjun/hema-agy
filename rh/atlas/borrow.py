"""Offline transfer retrieval over the reviewed roster. Never writes to atlas.db."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

from ..util import RHError, find_project, read_json
from .store import Atlas, home

MODEL = "BAAI/bge-small-en-v1.5@5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
FILES = {"model.onnx": "828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35",
         "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}
VERSION = 1
PREFIX = "Represent this sentence for searching relevant passages: "


def roster(at):
    if not at.db.execute("SELECT 1 FROM sqlite_master WHERE name='methods_core'").fetchone():
        raise RHError("此库缺少已筛选的 methods_core。请先核定名单，或使用 rh atlas transfer 并逐项核查档位。")
    items = {}
    sha = hashlib.sha256()
    for row in at.db.execute("SELECT paper_id,title,abstract FROM methods_core ORDER BY paper_id"):
        pid, title, abstract = row
        items[pid] = (title, abstract or "")
        sha.update(json.dumps(tuple(row), ensure_ascii=False).encode())
    if not items:
        raise RHError("methods_core 为空")
    return items, sha.hexdigest()


def action_span(abstract):
    """Extract up to two *verbatim* candidate sentences. No inferred claims."""
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract.strip())
    def score(s):
        return (2 * bool(re.search(r"\b(we|our|propos\w*|introduc\w*|specifically|key idea)\b", s, re.I))
                + 3 * bool(re.search(r"\b(by|via|leverag\w*|exploit\w*|utiliz\w*|enabl\w*|"
                                     r"instead|through|decoupl\w*|consists?|first|then)\b", s, re.I))
                - 4 * bool(re.search(r"\b(sota|state.of.the.art|outperform\w*|experiments?|"
                                     r"results?|benchmarks?|available|github)\b", s, re.I)))
    idx = sorted(range(len(sentences)), key=lambda i: -score(sentences[i]))
    return " ".join(sentences[i] for i in sorted(idx[:2]))


def conditions(abstract):
    # Surface the original wording (including negation), never decide fit from tokens.
    flags = re.compile(r"\b(?:few.shot|fine.tun\w*|test.time|adaptation|target (?:domain|set|data|labels?)|"
                       r"labe(?:l|ll)ed|image.level labels?|per class|unseen domains?|replay|"
                       r"training.free|unpaired|paired data|additional supervision|requires?|assum\w*|"
                       r"\d+ (?:GPUs?|hours?|days?))\b", re.I)
    lines = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract.strip())
    return sorted([s for s in lines if flags.search(s)], key=lambda s: -len(flags.findall(s)))[:2]


class Encoder:
    def __init__(self, threads=2):
        folder = Path(os.getenv("RH_BORROW_MODEL", home() / "borrow-model")).expanduser()
        for name, expected in FILES.items():
            file = folder / name
            if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
                raise RHError("模型文件缺失或校验失败 " + str(file))
        # Optional per-user packages, never imported from a supplied atlas path.
        packages = Path.home() / ".research-atlas/borrow-model/packages"
        if packages.is_dir():
            sys.path.append(str(packages))
        os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except (ImportError, OSError) as e:
            raise RHError("请为当前 Python 安装可选的 numpy、onnxruntime、tokenizers " + str(e)) from e
        self.np = np
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(folder / "model.onnx"), sess_options=opts,
                                            providers=["CPUExecutionProvider"])
        self.tokens = self.overflow = 0

    def encode(self, texts, query=False):
        np = self.np
        out = np.zeros((len(texts), 384), dtype=np.float32)
        pending = []
        for i, text in enumerate(texts):
            part = self.tokenizer.encode((PREFIX if query else "") + text)
            self.overflow += len(part.overflowing)
            for p in [part] + part.overflowing:
                pending.append((i, p.ids))
                self.tokens += len(p.ids)
        pending.sort(key=lambda pair: len(pair[1]))
        for start in range(0, len(pending), 16):
            batch = pending[start:start+16]
            ids = np.zeros((len(batch), len(batch[-1][1])), dtype=np.int64)
            for i, (_, seq) in enumerate(batch):
                ids[i, :len(seq)] = seq
            data = dict(input_ids=ids, attention_mask=(ids != 0).astype(np.int64),
                        token_type_ids=np.zeros_like(ids))
            vec = self.session.run(None, data)[0][:, 0]
            for vector, (i, seq) in zip(vec, batch):
                out[i] += vector * len(seq)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def index_path(at):
    return at.path.with_suffix(".borrow.db")


def lexical(db, items):
    db.execute("CREATE VIRTUAL TABLE docs USING fts5(title, abstract, tokenize='porter unicode61')")
    db.executemany("INSERT INTO docs(rowid,title,abstract) VALUES(?,?,?)",
                   ((i, *value) for i, value in items.items()))


def build_index(at, threads=8):
    start = time.monotonic()
    items, sha = roster(at)
    enc = Encoder(max(1, min(threads, 16)))
    path = index_path(at)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, suffix=".building") as f:
        temp = Path(f.name)
    db = sqlite3.connect(temp)
    try:
        lexical(db, items)
        db.execute("CREATE TABLE vecs(pid INTEGER PRIMARY KEY, whole BLOB, action BLOB)")
        db.execute("CREATE TABLE info(data TEXT)")
        keys = list(items)
        for base in range(0, len(keys), 1024):
            batch = keys[base:base+1024]
            whole = enc.encode([t + ". " + a for t, a in map(items.get, batch)])
            actions = enc.encode([action_span(a) or t for t, a in map(items.get, batch)])
            db.executemany("INSERT INTO vecs VALUES(?,?,?)",
                           ((pid, v.tobytes(), w.tobytes()) for pid, v, w in zip(batch, whole, actions)))
            print("%d/%d  %.1fs" % (base+len(batch), len(keys), time.monotonic()-start), file=sys.stderr, flush=True)
        stats = dict(schema=VERSION, model=MODEL, fingerprint=sha, papers=len(keys), tokens=enc.tokens,
                     overflow_chunks=enc.overflow, seconds=round(time.monotonic()-start, 2))
        db.execute("INSERT INTO info VALUES(?)", (json.dumps(stats),))
        db.commit()
        db.close()
        os.replace(temp, path)
        return stats
    finally:
        db.close()
        temp.unlink(missing_ok=True)


LANES = ("near", "far", "operation", "counter")


def fuse(lists, k=20):
    """Reciprocal rank fusion, exact ties keep first occurrence."""
    scores = {}
    for ids in lists:
        for rank, pid in enumerate(dict.fromkeys(ids), 1):
            scores[pid] = scores.get(pid, 0.) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


def interleave(lanes):
    # Each question gets a chance at the front even when fields use unrelated vocabularies.
    result = []
    for row in range(max(map(len, lanes), default=0)):
        for lane in lanes:
            if row < len(lane) and lane[row] not in result:
                result.append(lane[row])
    return result


class Search:
    def __init__(self, at, dense=True):
        self.items, self.sha = roster(at)
        self.warning = ""
        self.encoder = None
        path = index_path(at)
        db = None
        if path.is_file():
            try:
                db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
                stats = json.loads(db.execute("SELECT data FROM info").fetchone()[0])
                if (stats["schema"], stats["fingerprint"], stats["model"]) != (VERSION, self.sha, MODEL):
                    raise ValueError("索引版本或名单变更")
                if dense:
                    encoder = Encoder()
                    ids, whole, action = zip(*db.execute("SELECT pid,whole,action FROM vecs ORDER BY pid"))
                    if list(ids) != list(self.items):
                        raise ValueError("索引条目不完整")
                    np = encoder.np
                    self.vectors = [np.frombuffer(b"".join(col), dtype=np.float32).reshape((len(ids), 384))
                                    for col in (whole, action)]
                    self.ids = ids
                    self.encoder = encoder
            except (sqlite3.Error, ValueError, TypeError, KeyError, OSError, RHError) as exc:
                if db:
                    db.close()
                self.warning = str(exc)
                db = None
        if db is None:
            self.warning = (self.warning or "没有语义索引") + "，本次使用同名单关键词检索。可运行 rh atlas borrow-index。"
            db = sqlite3.connect(":memory:")
            lexical(db, self.items)
        self.db = db

    def close(self):
        self.db.close()

    def lexical(self, query):
        tokens = list(dict.fromkeys(Atlas._tokens(query)))[:64]
        if not tokens:
            return []
        match = " OR ".join('"%s"' % t for t in tokens)
        return [row[0] for row in self.db.execute(
            "SELECT rowid FROM docs WHERE docs MATCH ? ORDER BY bm25(docs,8,2),rowid LIMIT 80", (match,))]

    def rankings(self, queries):
        words = [self.lexical(q) for q in queries]
        channels = {"bm25": words}
        if self.encoder:
            qvec = self.encoder.encode(queries, query=True)
            for name, vectors in zip(("whole", "action"), self.vectors):
                scores = qvec @ vectors.T
                channels[name] = [[self.ids[i] for i in (-row).argsort(kind="stable")[:80]] for row in scores]
        return channels

    @staticmethod
    def combine(channels):
        return [fuse(lists)[:40] for lists in zip(*channels.values())]

    def find(self, at, brief, top):
        queries = [brief["queries"][lane] for lane in LANES]
        channels = self.rankings(queries)
        primary, supplement, negative = select_candidates(channels, top)

        def describe(pid, indices):
            row = at.paper(pid)
            ranks = {}
            for i in indices:
                if any(pid in seq[i] for seq in channels.values()):
                    ranks[LANES[i]] = {key: seq[i].index(pid)+1 for key, seq in channels.items() if pid in seq[i]}
            return dict(ref="atlas:%s" % pid, title=row["title"], venue=row["venue"], year=row["year"],
                        tier=row["tier"], domains=row.get("domains"), mechanisms=row.get("mechanisms"),
                        url=row.get("url"), doi=row.get("doi"), evidence=action_span(row["abstract"] or ""),
                        check_conditions=conditions(row["abstract"] or ""), ranks=ranks,
                        read_depth="abstract-only" if row["abstract"] else "title-only", fit="待核")
        return dict(corpus=len(self.items), channels=list(channels), warning=self.warning,
                    constraints=brief["constraints"], preserve=brief["preserve"],
                    candidates=[describe(pid, range(3)) for pid in primary],
                    method_order=[dict(ref="atlas:%s" % pid, title=self.items[pid][0])
                                  for pid in method_order(channels, top)],
                    semantic_extras=[describe(pid, range(3)) for pid in supplement],
                    counter_search=[describe(pid, [3]) for pid in negative])


def method_order(channels, top):
    # The separately evaluated method-similarity order must not displace
    # exact lexical matches. Counter-search results never vote here.
    if "whole" not in channels:
        return []
    return interleave(Search.combine(channels)[:3])[:top]


def select_candidates(channels, top):
    # Preserve a slot for each lexical query, irrespective of vector support.
    lexical_lanes = channels["bm25"]
    primary = interleave(lexical_lanes[:3])[:top]
    neg = [lexical_lanes[3]]
    extras = []
    if "whole" in channels:
        for group in ({"bm25": lexical_lanes, "whole": channels["whole"]}, channels):
            fused = Search.combine(group)
            extras.append(interleave(fused[:3]))
            neg.append(fused[3])
    supplement = [pid for pid in interleave(extras) if pid not in primary][:6]
    return primary, supplement, interleave(neg)[:3]


def project_candidates(project, brief):
    """Read only retained, verified research. Never promote prior hypotheses to article facts."""
    from ..cards import tokenize
    from ..lit.transfer import canonical
    if not project:
        return []
    rows = read_json(project / "research/lit/library.json", []) or []
    intent = " ".join([brief["pain"], brief["structure"]] + [brief["queries"][k] for k in LANES[:3]])
    query = {t for t in tokenize(intent) if len(t)>1}
    ranked = []
    for row in rows:
        if (row.get("verify") != "verified" or not canonical(row.get("venue")) or row.get("badge") == "warn_low_rep"
                or row.get("retention_tier") not in ("full", "partial")
                or (row.get("retention_tier") == "partial" and row.get("keep_focus") != "algo_idea")):
            continue
        mechanism = row.get("method_summary") or row.get("takeaway_algo") or ""
        text = " ".join(str(row.get(k) or "") for k in
                        ("title", "method_summary", "problem_and_setting", "takeaway_algo", "assumption", "limitations"))
        matched = query.intersection(tokenize(text))
        if len(matched) >= 2:
            info = {k: row.get(k) for k in ("title", "card", "key", "read_depth", "url", "evidence_loc", "depth_gap")}
            ranked.append((len(matched), dict(info, mechanism=mechanism[:400], matched=sorted(matched))))
    return [hit for _, hit in sorted(ranked, key=lambda pair: -pair[0])[:3]]


def run(at, args):
    from ..lit.transfer import load_brief
    brief = load_brief(args.brief)
    start = time.monotonic()
    engine = Search(at, dense=not args.lexical)
    try:
        result = engine.find(at, brief, max(3, min(30, args.top)))
    finally:
        engine.close()
    result["project_candidates"] = project_candidates(find_project(required=False), brief)
    result["seconds"] = round(time.monotonic()-start, 3)
    if args.web:
        from .. import webresearch
        result["web"] = webresearch.build(find_project(), "crossdomain", brief["pain"], brief=brief)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if result["warning"]:
        print(result["warning"])
    print("候选来自 %d 篇 · %s · %.2fs · 依据仅为摘要，迁移条件待核" %
          (result["corpus"], ", ".join(result["channels"]), result["seconds"]))
    print("保留", result["preserve"], " | 约束", result["constraints"])
    for key, label in (("candidates", "多路题摘候选"), ("semantic_extras", "语义补漏"),
                       ("counter_search", "反例检索命中，须核对是否构成反证")):
        print("\n" + label)
        for row in result[key]:
            print("%s [%s %s · %s] %s" % (row["ref"], row["venue"], row["year"], ",".join(row["ranks"]), row["title"]))
            print("  " + row["evidence"][:560])
            for line in row["check_conditions"]:
                if line not in row["evidence"][:560]:
                    print("  条件待核 · " + line[:350])
    if result["method_order"]:
        print("\n按操作相似性另排，完整条件请用 rh atlas show 核对")
        for row in result["method_order"]:
            print(row["ref"], row["title"])
    if result["project_candidates"]:
        print("\n项目中已保留的候选，按档案深度核查")
        for row in result["project_candidates"]:
            print(row["card"] or row["key"], row["title"], row["read_depth"])
    if args.web:
        print("网页 GPT 提示词", result["web"]["full"])
    return 0
