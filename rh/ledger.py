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

from . import records, yamlish
from .util import (RH_HOME, RHError, atomic_write, file_lock, next_id, now_iso, parse_iso,
                   read_json, rel, slugify, write_json)

KINDS = ["repro", "diagnosis", "probe", "main", "ablation", "legacy", "other"]
STATUSES = ["planned", "running", "succeeded", "failed", "lost", "cancelled", "imported"]
VERDICTS = ["supports", "refutes", "inconclusive", "n/a"]
FINISHED = ("succeeded", "failed", "lost", "cancelled", "imported")


def exp_root(project: Path) -> Path:
    return Path(project) / "experiments"


def find_exp(project: Path, exp_id: str) -> Path:
    root = exp_root(project)
    exp_id = exp_id.upper() if exp_id.lower().startswith("exp-") else exp_id
    if root.is_dir():
        for p in sorted(root.iterdir()):
            if p.is_dir() and (p.name == exp_id or p.name.startswith(exp_id + "-")):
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
        metrics_file: Optional[str] = None) -> Dict[str, Any]:
    if kind not in KINDS:
        raise RHError("kind must be one of %s" % ", ".join(KINDS))
    if not purpose or len(purpose.strip()) < 8:
        raise RHError("--purpose 必填且要具体：这次实验要验证什么？预期看到什么？")
    if hypothesis:
        records.find_record(project, hypothesis)
    root = exp_root(project)
    root.mkdir(parents=True, exist_ok=True)
    with file_lock(Path(project) / ".research" / "locks" / "exp.lock"):
        eid = next_id(root, "EXP", 3, "-")
        d = root / ("%s-%s" % (eid, slugify(title, 32)))
        d.mkdir(parents=True)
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
        "tags": tags or [], "metrics_file": metrics_file, "created": now_iso(), "started": None, "ended": None,
        "pid": None, "exit_code": None, "error_summary": None,
        "metrics": {"overall": {}, "slices": {}}, "artifacts": {"figures": [], "badcases": [], "checkpoints": []},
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
    meta = load_meta(project, exp_id)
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
    if detach:
        return meta
    try:
        proc.wait()
    except KeyboardInterrupt:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait()
    return refresh_one(project, meta["id"])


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
                badcases: Optional[List[str]] = None, checkpoints: Optional[List[str]] = None) -> Dict[str, Any]:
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
    arts = meta.setdefault("artifacts", {"figures": [], "badcases": [], "checkpoints": []})
    for key, vals in (("figures", figures), ("badcases", badcases), ("checkpoints", checkpoints)):
        for v in vals or []:
            if v not in arts.setdefault(key, []):
                arts[key].append(v)
    save_meta(project, meta)
    return meta


def close(project: Path, exp_id: str, verdict: str, conclusion: str, next_step: Optional[str] = None) -> Dict[str, Any]:
    if verdict not in VERDICTS:
        raise RHError("verdict must be one of %s" % ", ".join(VERDICTS))
    if not conclusion or len(conclusion.strip()) < 8:
        raise RHError("--conclusion 必填：这次实验印证/推翻了什么？")
    meta = refresh_one(project, exp_id)
    if meta["status"] in ("planned", "running"):
        raise RHError("%s is still %s; close it after it finishes" % (meta["id"], meta["status"]))
    meta["conclusion"] = {"verdict": verdict, "text": conclusion.strip(), "next": next_step, "at": now_iso(),
                          "by": os.environ.get("RH_AGENT", "human")}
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
    for d in sorted(root.iterdir()):
        if not d.is_dir() or not d.name.startswith("EXP-"):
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
