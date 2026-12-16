"""Experiment ledger: experiments/EXP-xxx-slug/{meta.json, summary.md, config/, run.log, metrics.json}.

Hypothesis first, run second, conclusion third.  The run wrapper never touches
training code: it injects RH_EXP_ID / RH_EXP_DIR and records what happened.
"""
from __future__ import annotations

import os
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import records, yamlish, collection
from .util import (RH_HOME, RHError, atomic_write, file_lock, next_id, now_iso, parse_iso,
                   read_json, rel, slugify, write_json)

KINDS = ["repro", "diagnosis", "explore", "probe", "main", "ablation", "legacy", "other"]
STATUSES = ["planned", "running", "succeeded", "failed", "lost", "cancelled", "imported"]
VERDICTS = ["supports", "refutes", "inconclusive", "n/a"]
FINISHED = ("succeeded", "failed", "lost", "cancelled", "imported")


def exp_root(project: Path) -> Path:
    return Path(project) / "experiments"


def find_exp(project: Path, exp_id: str) -> Path:
    root = exp_root(project)
    exp_id = exp_id.upper() if exp_id.lower().startswith("exp-") else exp_id
    if root.is_dir() and collection.EID.fullmatch(exp_id) and not collection.retained(project, exp_id):
        for p in sorted(root.iterdir()):
            if not p.is_symlink() and p.is_dir() and (p.name == exp_id or p.name.startswith(exp_id + "-")):
                return p
    raise RHError("experiment %s not found" % exp_id)


def load_meta(project: Path, exp_id: str) -> Dict[str, Any]:
    d = find_exp(project, exp_id)
    meta = read_json(d / "meta.json")
    if not isinstance(meta, dict):
        raise RHError("%s/meta.json is missing or invalid" % rel(d, project))
    meta["_dir"] = rel(d, project)
    return meta


def save_meta(project: Path, meta: Dict[str, Any]) -> None:
    d = Path(project) / meta["_dir"]
    if not d.is_dir() or d.is_symlink() or collection.retained(project, d.name):
        raise RHError('实验已移出工作区')
    clean = {k: v for k, v in meta.items() if not k.startswith("_")}
    clean["updated"] = now_iso()
    write_json(d / "meta.json", clean)
    atomic_write(d / "summary.md", render_summary(clean))


# ─── capture helpers ───────────────────────────────────────────────────────

def _git(project: Path, *args: str) -> Optional[str]:
    try:
        p = subprocess.run(["git", "-C", str(project)] + list(args), stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout if p.returncode == 0 else None


def git_info(project: Path, exp_dir: Path) -> Dict[str, Any]:
    commit = _git(project, "rev-parse", "HEAD")
    if commit is None:
        return {"commit": None, "note": "not a git repository"}
    status = _git(project, "status", "--porcelain", "--untracked-files=no") or ""
    info = {
        "commit": commit.strip(),
        "branch": (_git(project, "rev-parse", "--abbrev-ref", "HEAD") or "").strip(),
        "dirty": bool(status.strip()),
    }
    if info["dirty"]:
        diff = _git(project, "diff", "HEAD") or ""
        if len(diff) <= 5 * 1024 * 1024:
            atomic_write(exp_dir / "git.patch", diff)
            info["patch"] = "git.patch"
        else:
            info["patch"] = "too-large-not-saved"
    return info


def _flatten(d: Any, prefix: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flatten(v, "%s.%s" % (prefix, k) if prefix else str(k)))
    elif isinstance(d, list) and d and all(isinstance(x, dict) for x in d):
        for i, v in enumerate(d):
            out.update(_flatten(v, "%s[%d]" % (prefix, i)))
    else:
        out[prefix] = d
    return out


def _parse_config_file(path: Path) -> Optional[Dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    try:
        if path.suffix == ".json":
            import json

            data = json.loads(text)
        elif path.suffix in (".yaml", ".yml"):
            data = yamlish.load(text)
        else:
            return None
    except Exception:
        return None
    return data if isinstance(data, dict) else None


# ─── lifecycle ─────────────────────────────────────────────────────────────

def new(project: Path, title: str, kind: str, purpose: str, command: Optional[str] = None,
        hypothesis: Optional[str] = None, baseline: Optional[str] = None,
        compare_to: Optional[str] = None, configs: Optional[List[str]] = None,
        params: Optional[Dict[str, Any]] = None, dataset: Optional[str] = None,
        tags: Optional[List[str]] = None, cwd: Optional[str] = None,
        metrics_file: Optional[str] = None, *, task: Optional[str] = None,
        question_ref: Optional[str] = None, why_human: Optional[str] = None,
        how_brief: Optional[str] = None, guardrails: Optional[List[str]] = None,
        headline_metrics: Optional[List[str]] = None, category: Optional[str] = None,
        expectation: Optional[str] = None, lens: Optional[str] = None) -> Dict[str, Any]:
    if kind not in KINDS:
        raise RHError("kind must be one of %s" % ", ".join(KINDS))
    expectation = (expectation or "").strip()
    if kind == "explore" and len(expectation) < 6:
        raise RHError("探索实验必须先写 --expect：跑之前你预计会看到什么（没有预期就没有“意外”，见 docs/DESIGN_SOUL.md ①）")
    if not purpose or len(purpose.strip()) < 8:
        raise RHError("--purpose 必填且要具体：这次实验要验证什么？预期看到什么？")
    if hypothesis:
        if records.kind_of(hypothesis) != "hyp":
            raise RHError("--hypothesis 需要 H 编号，追问请用 rh hyp new --motivated-by 关联")
        records.find_record(project, hypothesis)
    from . import outline
    task = (task or "").strip()
    tags = list(tags or [])
    records.check_dispatch_approval(project, task)
    slot = outline.batch_slot(project, task, kind, category, title, tags, question_ref, compare_to)
    if slot:
        question_ref = question_ref or slot[1]
        category = "research"
        for c in configs or []:
            if not (Path(project) / c).is_file():
                raise RHError("config file not found: %s" % c)
    root = exp_root(project)
    root.mkdir(parents=True, exist_ok=True)
    with file_lock(Path(project) / ".research" / "locks" / "exp.lock"):
        if slot and slot[0].exists():
            raise RHError("本批已登记过该实验。失败重试沿用原编号，扩展清单需重新确认。")
        floor = int(next_id(root, "EXP", 3, "-")[4:])
        eid = "EXP-%03d" % max(floor, collection.sequence(project) + 1)
        d = root / ("%s-%s" % (eid, slugify(title, 32)))
        d.mkdir(parents=True)
        if slot:
            write_json(slot[0], eid)
    snap = []
    merged_params: Dict[str, Any] = {}
    for c in configs or []:
        src = (Path(project) / c) if not os.path.isabs(c) else Path(c)
        if not src.is_file():
            raise RHError("config file not found: %s" % c)
        (d / "config").mkdir(exist_ok=True)
        dst = d / "config" / src.name
        shutil.copy2(src, dst)
        snap.append({"source": rel(src, project), "snapshot": rel(dst, d)})
        parsed = _parse_config_file(src)
        if parsed:
            merged_params.update(_flatten(parsed))
    merged_params.update(params or {})
    ds = None
    if dataset:
        name, _, version = dataset.partition("@")
        ds = {"name": name, "version": version or None}
    meta: Dict[str, Any] = {
        "id": eid, "title": title, "kind": kind, "purpose": purpose.strip(),
        "hypothesis": hypothesis, "baseline": baseline, "compare_to": compare_to,
        "status": "planned", "command": command, "cwd": cwd or ".",
        "config_snapshot": snap, "params": merged_params, "dataset": ds,
        "git": git_info(project, d),
        "env": {"host": platform.node(), "python": platform.python_version(),
                "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES")},
        "owner": os.environ.get("RH_AGENT", "human"),
        "task": (task or "").strip() or None,
        "question_ref": (question_ref or "").strip() or None,
        "expectation": ({"text": expectation, "at": now_iso()} if expectation else None),
        "lens": (lens or "").strip() or None,
        "tags": tags or [], "metrics_file": metrics_file, "created": now_iso(), "started": None, "ended": None,
        "pid": None, "exit_code": None, "error_summary": None,
        "metrics": {"overall": {}, "slices": {}},
        "artifacts": {"figures": [], "badcases": [], "tables": [], "checkpoints": []},
        "human_digest": {
            "category": category if category in ("research", "infra") else None,
            "why_human": (why_human or "").strip() or None,
            "how_brief": (how_brief or "").strip() or None,
            "guardrails": [str(g).strip() for g in (guardrails or []) if str(g).strip()],
            "headline_metrics": [str(m).strip() for m in (headline_metrics or []) if str(m).strip()],
            "takeaway": None,
        },
        "conclusion": None,
    }
    meta["_dir"] = rel(d, project)
    save_meta(project, meta)
    if hypothesis:
        records.update(project, hypothesis, fields=None, add={"probes": [eid]},
                       log="登记实验 %s：%s" % (eid, purpose.strip()))
        hm, _, _ = records.load(project, hypothesis)
        if hm.get("status") == "open":
            records.update(project, hypothesis, fields={"status": "testing"})
    return meta


def _rh_cmd() -> str:
    return "%s %s" % (shlex.quote(sys.executable), shlex.quote(str(RH_HOME / "bin" / "rh")))


def run(project: Path, exp_id: str, detach: bool = False) -> Dict[str, Any]:
    with file_lock(Path(project) / ".research/locks" / ("refresh-%s.lock" % slugify(exp_id, 20))):
        proc, meta = _start_process(project, exp_id)
    if detach:
        return meta
    try:
        proc.wait()
    except KeyboardInterrupt:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait()
    return refresh_one(project, meta["id"])


def _start_process(project, exp_id):
    meta = load_meta(project, exp_id)
    records.check_dispatch_approval(project, meta.get("task"))
    from . import outline
    slot = outline.batch_slot(project, meta.get("task"), meta.get("kind"),
                              (meta.get("human_digest") or {}).get("category"), meta.get("title"),
                              meta.get("tags") or [], meta.get("question_ref"), meta.get("compare_to"))
    if slot and read_json(slot[0]) != meta["id"]:
        raise RHError("登记时的审批版本已变化，请按本批清单重新登记")
    if meta.get("kind") == "explore":
        expected = meta.get("expectation")
        if not isinstance(expected, dict) or not expected.get("at") or len(str(expected.get("text") or "").strip()) < 6:
            raise RHError("探索实验必须先登记预期")
    if meta["status"] not in ("planned", "failed", "lost", "cancelled"):
        raise RHError("%s is %s; only planned/failed/lost/cancelled runs can be (re)started" % (meta["id"], meta["status"]))
    if not meta.get("command"):
        raise RHError("%s has no command (create it with `rh exp new ... -- <command>`)" % meta["id"])
    d = Path(project) / meta["_dir"]
    for f in ("exit_code", "run.log"):
        if (d / f).exists() and meta["status"] != "planned":
            (d / f).rename(d / ("%s.prev-%s" % (f, now_iso().replace(":", ""))))
    env = dict(os.environ)
    env.update({"RH_EXP_ID": meta["id"], "RH_EXP_DIR": str(d.resolve()), "RH_PROJECT": str(Path(project).resolve())})
    cwd = (Path(project) / (meta.get("cwd") or ".")).resolve()
    # the user command runs in its own `bash -c` so even a syntax error still yields an exit code
    wrapper = 'bash -c %s\ncode=$?\necho "$code" > %s\n%s exp refresh %s >/dev/null 2>&1\nexit "$code"\n' % (
        shlex.quote(meta["command"]), shlex.quote(str(d / "exit_code")), _rh_cmd(), meta["id"])
    meta.update({"status": "running", "started": now_iso(), "ended": None, "exit_code": None, "error_summary": None})
    log = open(d / "run.log", "ab")
    try:
        proc = subprocess.Popen(["bash", "-c", wrapper], cwd=str(cwd), env=env, stdout=log,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                start_new_session=True)
    finally:
        log.close()
    meta["pid"] = proc.pid
    save_meta(project, meta)
    return proc, meta


def _pid_alive(pid: Optional[int]) -> bool:
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:  # zombie check (Linux)
        with open("/proc/%d/stat" % int(pid)) as fh:
            return fh.read().split(")")[-1].split()[0] != "Z"
    except OSError:
        return True


def error_summary(log_path: Path, max_lines: int = 12) -> Optional[str]:
    try:
        with open(log_path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 64 * 1024))
            tail = fh.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return None
    hint = ""
    joined = "\n".join(tail[-200:])
    if "CUDA out of memory" in joined or "OutOfMemoryError" in joined:
        hint = "[显存不足 OOM] "
    elif re.search(r"\bKilled\b", joined):
        hint = "[进程被系统杀死，可能是内存不足] "
    idx = max((i for i, ln in enumerate(tail) if ln.startswith("Traceback (most recent call last)")), default=-1)
    if idx >= 0:
        block = [ln for ln in tail[idx:] if ln.strip()]
        return hint + "\n".join(block[-max_lines:])
    errs = [ln for ln in tail if re.search(r"error|exception|fatal|killed", ln, re.I)]
    if errs:
        return hint + "\n".join(errs[-max_lines:])
    nonempty = [ln for ln in tail if ln.strip()]
    return hint + "\n".join(nonempty[-5:]) if nonempty else (hint or None)


def ingest_metrics_file(meta: Dict[str, Any], path: Path) -> None:
    data = read_json(path)
    if not isinstance(data, dict):
        raise RHError("metrics file %s is not a JSON object" % path)
    m = meta.setdefault("metrics", {"overall": {}, "slices": {}})
    if "overall" in data or "slices" in data:
        m.setdefault("overall", {}).update(data.get("overall") or {})
        for s, vals in (data.get("slices") or {}).items():
            m.setdefault("slices", {}).setdefault(s, {}).update(vals or {})
        for k, v in data.items():
            if k not in ("overall", "slices"):
                m.setdefault("extra", {})[k] = v
    else:
        m.setdefault("overall", {}).update({k: v for k, v in data.items() if isinstance(v, (int, float))})


def refresh_one(project: Path, exp_id: str) -> Dict[str, Any]:
    with file_lock(Path(project) / ".research" / "locks" / ("refresh-%s.lock" % slugify(exp_id, 20))):
        meta = load_meta(project, exp_id)
        if meta["status"] != "running":
            return meta
        d = Path(project) / meta["_dir"]
        code_file = d / "exit_code"
        if code_file.is_file():
            try:
                code = int(code_file.read_text().strip() or "1")
            except ValueError:
                code = 1
            meta["exit_code"] = code
            meta["status"] = "succeeded" if code == 0 else "failed"
            meta["ended"] = now_iso()
            if code != 0:
                meta["error_summary"] = error_summary(d / "run.log")
            # $RH_EXP_DIR/metrics.json, plus --metrics-file for code we cannot modify (official baselines)
            sources = [d / "metrics.json"]
            if meta.get("metrics_file"):
                mf = Path(meta["metrics_file"])
                sources.append(mf if mf.is_absolute() else Path(project) / (meta.get("cwd") or ".") / mf)
            for src in sources:
                if src.is_file():
                    try:
                        ingest_metrics_file(meta, src)
                    except RHError as exc:
                        meta["error_summary"] = (meta.get("error_summary") or "") + "\n[%s] %s" % (src.name, exc)
            save_meta(project, meta)
        elif not _pid_alive(meta.get("pid")):
            meta["status"] = "lost"
            meta["ended"] = now_iso()
            meta["error_summary"] = "进程已消失且未写出退出码（可能服务器重启/断连/被 kill）。\n" + (
                error_summary(d / "run.log") or "")
            save_meta(project, meta)
        return meta


def refresh_all(project: Path) -> List[Dict[str, Any]]:
    return [refresh_one(project, m["id"]) for m in list_exps(project) if m.get("status") == "running"]


def set_metrics(project: Path, exp_id: str, file: Optional[str] = None, sets: Optional[Dict[str, Any]] = None,
                slices: Optional[List[str]] = None, figures: Optional[List[str]] = None,
                badcases: Optional[List[str]] = None, checkpoints: Optional[List[str]] = None,
                tables: Optional[List[str]] = None, headline_metrics: Optional[List[str]] = None) -> Dict[str, Any]:
    meta = load_meta(project, exp_id)
    if file:
        ingest_metrics_file(meta, Path(project) / file if not os.path.isabs(file) else Path(file))
    m = meta.setdefault("metrics", {"overall": {}, "slices": {}})
    for k, v in (sets or {}).items():
        m.setdefault("overall", {})[k] = v
    for s in slices or []:
        # format: slice_name:metric=value
        if ":" not in s or "=" not in s:
            raise RHError("--slice expects name:metric=value, got %r" % s)
        name, kv = s.split(":", 1)
        k, v = kv.split("=", 1)
        m.setdefault("slices", {}).setdefault(name.strip(), {})[k.strip()] = yamlish._scalar(v)
    arts = meta.setdefault("artifacts", {"figures": [], "badcases": [], "tables": [], "checkpoints": []})
    for key, vals in (("figures", figures), ("badcases", badcases), ("tables", tables), ("checkpoints", checkpoints)):
        for v in vals or []:
            if v not in arts.setdefault(key, []):
                arts[key].append(v)
    if headline_metrics:
        hd = meta.setdefault("human_digest", {})
        cur = hd.setdefault("headline_metrics", [])
        for hm in headline_metrics:
            s_hm = str(hm).strip()
            if s_hm and s_hm not in cur:
                cur.append(s_hm)
    save_meta(project, meta)
    return meta


def set_digest(project: Path, exp_id: str, *, why_human: Optional[str] = None,
               how_brief: Optional[str] = None, guardrails: Optional[List[str]] = None,
               takeaway: Optional[str] = None, headline_metrics: Optional[List[str]] = None,
               category: Optional[str] = None, task: Optional[str] = None,
               question_ref: Optional[str] = None, add_tags: Optional[List[str]] = None,
               replace_guardrails: bool = False, display=None) -> Dict[str, Any]:
    """Update human-facing experiment digest fields atomically without disturbing execution state."""
    with file_lock(Path(project) / ".research" / "locks" / ("refresh-%s.lock" % slugify(exp_id, 20))):
        meta = load_meta(project, exp_id)
        hd = meta.setdefault("human_digest", {})
        from .outline import confirm_batches
        if confirm_batches(project) and (
                (task is not None and task.strip() != meta.get("task"))
                or (category is not None and category != hd.get("category"))
                or any(t.startswith("branch:") and t not in (meta.get("tags") or []) for t in add_tags or [])):
            raise RHError("已登记实验不可通过改摘要变更任务、分支或类别")
        if display is not None:
            hd["display"] = collection.validate_display(display)
        if why_human is not None:
            hd["why_human"] = why_human.strip() or None
        if how_brief is not None:
            hd["how_brief"] = how_brief.strip() or None
        if takeaway is not None:
            hd["takeaway"] = takeaway.strip() or None
        if category is not None:
            if category and category not in ("research", "infra"):
                raise RHError("category must be research or infra")
            hd["category"] = category or None
        if guardrails is not None:
            cleaned = [str(g).strip() for g in guardrails if str(g).strip()]
            if replace_guardrails or not hd.get("guardrails"):
                hd["guardrails"] = cleaned
            else:
                cur = list(hd.get("guardrails") or [])
                for g in cleaned:
                    if g not in cur:
                        cur.append(g)
                hd["guardrails"] = cur
        if headline_metrics is not None:
            hd["headline_metrics"] = [str(x).strip() for x in headline_metrics if str(x).strip()]
        if task is not None:
            meta["task"] = task.strip() or None
        if question_ref is not None:
            meta["question_ref"] = question_ref.strip() or None
        if add_tags:
            cur_tags = meta.setdefault("tags", [])
            for t in add_tags:
                st = str(t).strip()
                if st and st not in cur_tags:
                    cur_tags.append(st)
        hd["updated_at"] = now_iso()
        hd["updated_by"] = os.environ.get("RH_AGENT", "human")
        save_meta(project, meta)
        return meta


def close(project: Path, exp_id: str, verdict: str, conclusion: str, next_step: Optional[str] = None,
          observed: Optional[str] = None, attribution: Optional[str] = None, *,
          takeaway: Optional[str] = None, guardrails: Optional[List[str]] = None) -> Dict[str, Any]:
    if verdict not in VERDICTS:
        raise RHError("verdict must be one of %s" % ", ".join(VERDICTS))
    if not conclusion or len(conclusion.strip()) < 8:
        raise RHError("--conclusion 必填：这次实验印证/推翻了什么？")
    meta = refresh_one(project, exp_id)
    if meta["status"] in ("planned", "running"):
        raise RHError("%s is still %s; close it after it finishes" % (meta["id"], meta["status"]))
    if isinstance(meta.get("conclusion"), dict):
        meta.setdefault("review_history", []).append(meta["conclusion"])
    meta["conclusion"] = {"observed": observed, "attribution": attribution, "verdict": verdict, "text": conclusion.strip(), "next": next_step, "at": now_iso(),
                          "by": os.environ.get("RH_AGENT", "human")}
    if takeaway or guardrails:
        hd = meta.setdefault("human_digest", {})
        if takeaway:
            hd["takeaway"] = takeaway.strip()
        if guardrails:
            cur = list(hd.get("guardrails") or [])
            for g in guardrails:
                sg = str(g).strip()
                if sg and sg not in cur:
                    cur.append(sg)
            hd["guardrails"] = cur
        hd["updated_at"] = now_iso()
        hd["updated_by"] = os.environ.get("RH_AGENT", "human")
    save_meta(project, meta)
    if meta.get("hypothesis"):
        records.update(project, meta["hypothesis"],
                       log="%s 结论：%s — %s%s" % (meta["id"], verdict, conclusion.strip(),
                                                  ("；下一步：" + next_step) if next_step else ""))
    return meta


def cancel(project: Path, exp_id: str) -> Dict[str, Any]:
    meta = load_meta(project, exp_id)
    if meta["status"] == "running" and meta.get("pid"):
        try:
            os.killpg(int(meta["pid"]), signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
    meta["status"] = "cancelled"
    meta["ended"] = now_iso()
    save_meta(project, meta)
    return meta


def list_exps(project: Path, status: Optional[str] = None, kind: Optional[str] = None) -> List[Dict[str, Any]]:
    out = []
    root = exp_root(project)
    if not root.is_dir():
        return out
    kept = set(collection.visibility(project)['kept'])
    for d in sorted(root.iterdir()):
        if d.is_symlink() or not d.is_dir() or not d.name.startswith("EXP-"):
            continue
        match = collection.EID.match(d.name)
        if match and match.group() in kept:
            continue
        meta = read_json(d / "meta.json")
        if not isinstance(meta, dict):
            meta = {"id": d.name.split("-")[0] + "-" + d.name.split("-")[1], "title": d.name,
                    "status": "malformed"}
        meta["_dir"] = rel(d, project)
        if status and meta.get("status") != status:
            continue
        if kind and meta.get("kind") != kind:
            continue
        out.append(meta)
    return out


def compare(project: Path, a: str, b: str) -> Dict[str, Any]:
    ma, mb = load_meta(project, a), load_meta(project, b)
    pa, pb = _flatten(ma.get("params") or {}), _flatten(mb.get("params") or {})
    keys = sorted(set(pa) | set(pb))
    param_diff = [{"key": k, "a": pa.get(k, "<unset>"), "b": pb.get(k, "<unset>")} for k in keys if pa.get(k, "<unset>") != pb.get(k, "<unset>")]
    ctx = []
    for field in ("command", "dataset", "baseline", "cwd"):
        if ma.get(field) != mb.get(field):
            ctx.append({"key": field, "a": ma.get(field), "b": mb.get(field)})
    ga, gb = ma.get("git") or {}, mb.get("git") or {}
    for field in ("commit", "dirty"):
        if ga.get(field) != gb.get(field):
            ctx.append({"key": "git." + field, "a": ga.get(field), "b": gb.get(field)})
    mfa, mfb = _flatten((ma.get("metrics") or {})), _flatten((mb.get("metrics") or {}))
    metric_diff = []
    for k in sorted(set(mfa) | set(mfb)):
        va, vb = mfa.get(k), mfb.get(k)
        delta = (vb - va) if isinstance(va, (int, float)) and isinstance(vb, (int, float)) else None
        metric_diff.append({"key": k, "a": va, "b": vb, "delta": delta})
    return {"a": ma["id"], "b": mb["id"], "context_diff": ctx, "param_diff": param_diff, "metric_diff": metric_diff}


def import_legacy(project: Path, path: str, title: Optional[str] = None, note: Optional[str] = None) -> Dict[str, Any]:
    src = Path(project) / path
    if not src.exists():
        raise RHError("legacy path not found: %s" % path)
    meta = new(project, title or ("legacy " + src.name), "legacy",
               purpose=note or "历史实验导入（目的未知，请补充：当时想验证什么？）")
    meta = load_meta(project, meta["id"])
    meta["status"] = "imported"
    meta["legacy_path"] = rel(src, project)
    meta["git"] = {"commit": None, "note": "imported; original code version unknown"}
    cand = []
    if src.is_dir():
        for pat in ("metrics.json", "results.json", "eval*.json", "*.log"):
            cand.extend(sorted(src.glob(pat))[:3])
    for c in cand:
        if c.suffix == ".json":
            try:
                ingest_metrics_file(meta, c)
                meta.setdefault("notes", []).append("metrics imported from " + rel(c, project))
                break
            except RHError:
                continue
    save_meta(project, meta)
    return meta


# ─── human-facing digest synthesis (read-only) ────────────────────────────

_PRIMARY_METRIC_RE = re.compile(
    r"(macro_?f1|f1|auroc|auc|balanced_?acc|acc|dice|iou|miou|map|ap|hd95|ndcg|recall|sens|spec|hit)",
    re.I,
)
_AUX_METRIC_RE = re.compile(r"(_s$|_sec$|per_s$|size$|cases$|pairs$|runs$|total$|count$)", re.I)
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif"}
_TABLE_EXTS = {".csv", ".tsv"}


def infer_category(meta: Dict[str, Any]) -> str:
    hd = meta.get("human_digest") or {}
    if hd.get("category") in ("research", "infra"):
        return hd["category"]
    tags = {str(t).lower() for t in (meta.get("tags") or [])}
    if tags & {"infra", "tool", "harness", "self-test"}:
        return "infra"
    cmd = str(meta.get("command") or "")
    if meta.get("kind") == "other" and not meta.get("dataset") and not meta.get("baseline"):
        if "rh atlas" in cmd or "scratch/borrow" in cmd:
            return "infra"
    return "research"


def _auto_guardrails(meta: Dict[str, Any]) -> List[str]:
    """Extract only 1-4 high-signal choices a human cares about (never dump raw solver params)."""
    p = meta.get("params") or {}
    if not isinstance(p, dict):
        return []
    tips: List[str] = []
    if p.get("decisions"):
        decs = ", ".join(str(x) for x in (p["decisions"] if isinstance(p["decisions"], list) else [p["decisions"]]))
        tips.append("遵循人类拍板：%s" % decs)
    src, ext = p.get("source"), p.get("external")
    if src or ext:
        ext_s = ", ".join(str(x) for x in (ext if isinstance(ext, list) else [ext])) if ext else "无"
        tips.append("源库 → 外测库：%s → %s（零目标调参）" % (src or "未指定", ext_s))
    if p.get("models"):
        ms = ", ".join(str(x) for x in (p["models"] if isinstance(p["models"], list) else [p["models"]]))
        tips.append("对比模型：%s" % ms)
    if p.get("input") or p.get("resolution") or p.get("img_size"):
        sz = p.get("input") or p.get("resolution") or p.get("img_size")
        extra = []
        if p.get("aspect"):
            extra.append("长短边比>%s等比缩放" % p["aspect"])
        if p.get("pad"):
            extra.append("%s补边" % p["pad"])
        tips.append("输入规格：%s%s" % (sz, ("（" + " + ".join(extra) + "）") if extra else ""))
    seeds = [f"{k}={p[k]}" for k in ("split_seed", "seed") if k in p and p[k] is not None]
    if p.get("bootstrap"):
        seeds.append("配对重抽样=%s次" % p["bootstrap"])
    if seeds and len(tips) < 4:
        tips.append("划分与统计控制：%s" % "，".join(seeds))
    return tips[:4]


def _auto_how_brief(meta: Dict[str, Any]) -> Optional[str]:
    p = meta.get("params") or {}
    parts = []
    ds = meta.get("dataset") or {}
    if isinstance(ds, dict) and ds.get("name"):
        parts.append("数据集 %s%s" % (ds["name"], ("@" + str(ds["version"])) if ds.get("version") else ""))
    elif isinstance(p, dict) and (p.get("source") or p.get("external")):
        ext = p.get("external")
        ext_s = "/".join(str(x) for x in ext) if isinstance(ext, list) else str(ext or "")
        parts.append("%s 训练读出 → %s 外测" % (p.get("source") or "源端", ext_s or "外库"))
    if meta.get("baseline"):
        parts.append("基线口径 %s" % meta["baseline"])
    if isinstance(p, dict) and p.get("models"):
        ms = p["models"] if isinstance(p["models"], list) else [p["models"]]
        parts.append("涵盖 %d 个模型（%s）" % (len(ms), " / ".join(str(x) for x in ms[:5])))
    if meta.get("compare_to"):
        parts.append("对比 %s" % meta["compare_to"])
    return " · ".join(parts) if parts else None


def pick_headline_metrics(meta: Dict[str, Any], limit: int = 4) -> List[str]:
    overall = ((meta.get("metrics") or {}).get("overall") or {})
    if not overall:
        return []
    hd = meta.get("human_digest") or {}
    explicit = [k for k in (hd.get("headline_metrics") or []) if k in overall]
    if explicit:
        return explicit[:limit]
    keys = list(overall.keys())
    scored = sorted(
        range(len(keys)),
        key=lambda i: (
            0 if _PRIMARY_METRIC_RE.search(keys[i]) else (2 if _AUX_METRIC_RE.search(keys[i]) else 1),
            i,
        ),
    )
    return [keys[i] for i in scored[:limit]]


def discover_visuals(project: Path, meta: Dict[str, Any]) -> Dict[str, List[str]]:
    """Merge registered figures/badcases/tables with files found inside the experiment folder."""
    arts = meta.get("artifacts") or {}
    figs = list(arts.get("figures") or [])
    bads = list(arts.get("badcases") or [])
    tbls = list(arts.get("tables") or [])
    rel_dir = meta.get("_dir")
    if rel_dir:
        d = Path(project) / rel_dir
        if d.is_dir():
            seen = set(figs) | set(bads) | set(tbls)
            for p in sorted(d.rglob("*")):
                if not p.is_file():
                    continue
                rel_p = rel(p, project)
                rel_in_exp = rel(p, d)
                if rel_in_exp.startswith("config/") or p.name in ("summary.md", "notes.md", "meta.json", "metrics.json", "git.patch"):
                    continue
                if p.name.startswith(("run.log", "exit_code")):
                    continue
                if rel_p in seen or rel_in_exp in seen:
                    continue
                ext = p.suffix.lower()
                if ext in _IMG_EXTS:
                    target = bads if ("badcase" in rel_in_exp.lower() or "error" in rel_in_exp.lower() or "fail" in rel_in_exp.lower()) else figs
                    if len(target) < 24:
                        target.append(rel_p)
                        seen.add(rel_p)
                elif ext in _TABLE_EXTS and p.stat().st_size <= 512 * 1024:
                    if len(tbls) < 12:
                        tbls.append(rel_p)
                        seen.add(rel_p)
    return {"figures": figs, "badcases": bads, "tables": tbls}


def human_view(project: Path, meta: Dict[str, Any]) -> Dict[str, Any]:
    """Build a clean, human-centric summary of an experiment without mutating disk."""
    hd = meta.get("human_digest") or {}
    concl = meta.get("conclusion") if isinstance(meta.get("conclusion"), dict) else {}
    vis = discover_visuals(project, meta)
    guardrails = list(hd.get("guardrails") or []) or _auto_guardrails(meta)
    headlines = pick_headline_metrics(meta, limit=4)
    overall = ((meta.get("metrics") or {}).get("overall") or {})
    return collection.reader_view(project, meta, {
        "category": infer_category(meta),
        "has_explicit_digest": bool(hd.get("why_human") or hd.get("takeaway")),
        "task": meta.get("task"),
        "question_ref": meta.get("question_ref") or meta.get("hypothesis"),
        "why_human": hd.get("why_human") or meta.get("purpose") or "",
        "how_brief": hd.get("how_brief") or _auto_how_brief(meta) or "",
        "guardrails": guardrails,
        "takeaway": hd.get("takeaway") or concl.get("text") or "",
        "headline_metrics": headlines,
        "headline_values": {k: overall[k] for k in headlines if k in overall},
        "figures": vis["figures"],
        "badcases": vis["badcases"],
        "tables": vis["tables"],
    })


# ─── rendering ─────────────────────────────────────────────────────────────

def _fmt(v: Any) -> str:
    if isinstance(v, float):
        return "%.4g" % v
    return str(v)


def render_summary(meta: Dict[str, Any]) -> str:
    L = ["# %s — %s" % (meta["id"], meta.get("title", "")), "",
         "> 本文件由 `rh exp` 自动生成，请勿手改；自由笔记写在同目录 notes.md。", "",
         "| 字段 | 值 |", "|---|---|"]
    for k in ("kind", "status", "hypothesis", "baseline", "compare_to", "owner", "created", "started", "ended", "exit_code"):
        if meta.get(k) not in (None, ""):
            L.append("| %s | %s |" % (k, _fmt(meta.get(k))))
    ds = meta.get("dataset") or {}
    if ds:
        L.append("| dataset | %s@%s |" % (ds.get("name"), ds.get("version") or "?"))
    g = meta.get("git") or {}
    if g.get("commit"):
        L.append("| git | %s%s |" % (g["commit"][:10], " (dirty, 见 git.patch)" if g.get("dirty") else ""))
    L += ["", "## 目的 / 假设", meta.get("purpose", ""), ""]
    hd = meta.get("human_digest") or {}
    if any(hd.get(k) for k in ("why_human", "how_brief", "guardrails", "takeaway")):
        L += ["## 人类速读摘要"]
        if hd.get("why_human"):
            L.append("- **当时为啥做**：%s" % hd["why_human"])
        if hd.get("how_brief"):
            L.append("- **大概怎么做**：%s" % hd["how_brief"])
        for g in hd.get("guardrails") or []:
            L.append("- **关键设定（防误解）**：%s" % g)
        if hd.get("takeaway"):
            L.append("- **人话结论**：%s" % hd["takeaway"])
        L.append("")
    if meta.get("command"):
        L += ["## 命令", "```bash", meta["command"], "```", ""]
    m = meta.get("metrics") or {}
    if m.get("overall"):
        L += ["## 指标", "| 指标 | 值 |", "|---|---|"] + ["| %s | %s |" % (k, _fmt(v)) for k, v in m["overall"].items()] + [""]
    if m.get("slices"):
        metrics = sorted({k for v in m["slices"].values() for k in (v or {})})
        L += ["## 切片指标", "| 切片 | " + " | ".join(metrics) + " |", "|---|" + "---|" * len(metrics)]
        for s, vals in m["slices"].items():
            L.append("| %s | %s |" % (s, " | ".join(_fmt((vals or {}).get(x, "")) for x in metrics)))
        L.append("")
    if meta.get("error_summary"):
        L += ["## 报错摘要", "```", meta["error_summary"], "```", ""]
    c = meta.get("conclusion")
    L += ["## 复盘结论"]
    if c:
        L += ["- 判定：**%s**" % c.get("verdict"), "- 结论：%s" % c.get("text")]
        for key, label in (("observed", "实测"), ("attribution", "归因与不确定性")):
            if c.get(key):
                L.append("- %s：%s" % (label, c[key]))
        if c.get("next"):
            L.append("- 下一步：%s" % c["next"])
    else:
        L.append("（尚未复盘：`rh exp close %s --verdict … --conclusion …`）" % meta["id"])
    return "\n".join(L) + "\n"


def review_debt(project: Path, hours: float = 48) -> List[Dict[str, Any]]:
    """Finished experiments without a conclusion for longer than `hours`."""
    import datetime as _dt

    now = _dt.datetime.now().astimezone()
    out = []
    for m in list_exps(project):
        if m.get("status") in ("succeeded", "failed", "lost") and not m.get("conclusion"):
            ended = parse_iso(m.get("ended")) or parse_iso(m.get("created"))
            age = (now - ended).total_seconds() / 3600 if ended else 1e9
            if age >= hours:
                out.append({"id": m["id"], "title": m.get("title"), "status": m.get("status"), "age_hours": round(age, 1)})
    return out
