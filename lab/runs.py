"""`lab run R003 E1 -- python train.py ...`: the only way experiments are launched.

* refuses experiments the researcher has not approved, or whose card has no
  written expectation (正常应该看到 / 看到什么算意外);
* gives every run one folder runs/R003/E1/<time>[-name]/ and exports
  LAB_RUN_DIR so all outputs land there (no more files scattered everywhere);
* records command, git commit, declared datasets, start/end and exit code.
"""
from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .core import P, LabError, norm_item, norm_round, now, read_json, read_text, stamp, write_json
from . import rounds


def _git(root: Path, *args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def preflight(p: P, rid: str, eid: str) -> Dict[str, Any]:
    rid, eid = norm_round(rid), norm_item(eid, "E")
    d = p.round_dir(rid)
    if eid in rounds.trashed_exps(p, rid):
        raise LabError("%s %s 已被研究员放进回收站，不能再跑。" % (rid, eid))
    if eid not in rounds.approved(p, rid):
        item = rounds.decisions(p, rid).get(eid, {})
        if item.get("state") == "approved" and item.get("changed"):
            raise LabError("%s %s 的卡片在研究员批准之后被改过，批准已失效。不要改回去绕过；"
                           "请研究员在看板上重新看一遍再批准。" % (rid, eid))
        raise LabError("%s %s 没有被研究员批准（当前：%s）。没批准的不跑；需要的话请研究员在看板上批准。"
                       % (rid, eid, rounds.APPROVAL_STATES.get(item.get("state"), "未决定")))
    plan = rounds.parse_plan(read_text(d / "plan.md"))
    card = next((c for c in plan["cards"] if c["id"] == eid), None)
    if not card:
        raise LabError("方案里找不到 %s。" % eid)
    f = card["fields"]
    if not f.get("正常应该看到") or not f.get("看到什么算意外"):
        raise LabError("%s 的卡片没写跑前预期（正常应该看到 / 看到什么算意外），不能跑。" % eid)
    result = rounds.parse_results(read_text(d / "results.md")).get(eid, {})
    if result.get("state", "").startswith("停下问你") and not rounds.answered(p, rid, eid, result["question"]):
        raise LabError("%s 还在等研究员回答，其他批准项可继续。" % eid)
    if any(r.get("exp") == eid and r.get("status") == "running" for r in list_runs(p, rid)):
        raise LabError("%s 已在运行，先核对现有进程，避免重复启动。" % eid)
    return {"round": rid, "exp": eid, "card": card, "question": result.get("question", "")}


def start(p: P, rid: str, eid: str, cmd: List[str], name: str = "", data: str = "",
          detach: bool = False, note: str = "", gpu: str = "") -> Dict[str, Any]:
    if not cmd:
        raise LabError("在 -- 后面写要运行的命令，例如：lab run R003 E1 --data 数据集A -- python src/train.py")
    info = preflight(p, rid, eid)
    rid, eid = info["round"], info["exp"]
    decision = None
    if info["question"] and rounds.answered(p, rid, eid, info["question"]):
        decision = rounds.load_answers(p, rid)[eid][-1]
        if not note.strip():
            raise LabError("%s 已收到回答。用 --note 简记据此改了什么，照旧也写一句。" % eid)
    run_id = stamp() + (("-" + "".join(ch for ch in name if ch.isalnum() or ch in "-_")[:30]) if name else "")
    rd = p.runs / rid / eid / run_id
    rd.mkdir(parents=True, exist_ok=False)
    declared = [x.strip() for x in data.replace("，", ",").split(",") if x.strip()]
    meta: Dict[str, Any] = {
        "round": rid, "exp": eid, "run": run_id, "cmd": cmd, "cmd_text": " ".join(shlex.quote(c) for c in cmd),
        "cwd": str(p.root), "data": declared, "note": note,
        "git": _git(p.root, "rev-parse", "--short", "HEAD"),
        "git_dirty": bool(_git(p.root, "status", "--porcelain", "--untracked-files=no")),
        "cuda": gpu or os.environ.get("CUDA_VISIBLE_DEVICES", ""), "started": now(), "status": "running",
        "plan_data": info["card"]["fields"].get("数据", ""),
    }
    if decision:
        meta["decision"] = decision
    meta["card"] = rounds.card_hash(info["card"])
    warn = data_mismatch(p, declared, info["card"]["text"])
    if warn:
        meta["data_warning"] = warn
    if detach:
        meta["detached"] = True
    write_json(rd / "meta.json", meta)
    env = dict(os.environ, LAB_RUN_DIR=str(rd), LAB_ROUND=rid, LAB_EXP=eid, PYTHONUNBUFFERED="1")
    if gpu:
        env["CUDA_VISIBLE_DEVICES"] = gpu
    if detach:
        tool = str(Path(__file__).resolve().parent.parent)
        code = "import sys; sys.path[:0] = [sys.argv.pop(1)]; from lab.runs import supervise; supervise(__import__('pathlib').Path(sys.argv[1]))"
        sup = subprocess.Popen([sys.executable, "-c", code, tool, str(rd)], cwd=str(p.root), env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True)
        # Only the child writes subsequent status, even when it exits immediately.
        meta["supervisor_pid"] = sup.pid
        return {"dir": rd, "meta": meta, "supervisor": sup}
    meta = supervise(rd, echo=True)
    return {"dir": rd, "meta": meta}


def supervise(rd: Path, echo: bool = False) -> Dict[str, Any]:
    """Run meta.json's command with output into log.txt, then stamp status, exit code and minutes."""
    meta = read_json(rd / "meta.json", {}) or {}
    if meta.get("detached"):
        meta["supervisor_pid"] = os.getpid()
    env = dict(os.environ, LAB_RUN_DIR=str(rd), LAB_ROUND=meta.get("round", ""), LAB_EXP=meta.get("exp", ""),
               PYTHONUNBUFFERED="1")
    if meta.get("cuda"):
        env["CUDA_VISIBLE_DEVICES"] = meta["cuda"]
    t0 = time.time()
    with open(rd / "log.txt", "ab") as log:
        try:
            proc = subprocess.Popen(meta["cmd"], cwd=meta.get("cwd") or None, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        except OSError as exc:
            meta.update({"status": "failed", "ended": now(), "error": str(exc)})
            write_json(rd / "meta.json", meta)
            raise LabError("命令没能启动：%s" % exc)
        meta["pid"] = proc.pid
        write_json(rd / "meta.json", meta)
        try:
            assert proc.stdout is not None
            for chunk in iter(proc.stdout.readline, b""):
                log.write(chunk)
                log.flush()
                if echo:
                    out = getattr(sys.stdout, "buffer", None)
                    if out is not None:
                        out.write(chunk)
                    else:
                        sys.stdout.write(chunk.decode("utf-8", "replace"))
                    sys.stdout.flush()
            code = proc.wait()
        except KeyboardInterrupt:
            proc.send_signal(signal.SIGINT)
            code = proc.wait()
        finally:
            if proc.stdout is not None:
                proc.stdout.close()
    meta.update({"status": "finished" if code == 0 else "failed", "exit_code": code, "ended": now(),
                 "minutes": round((time.time() - t0) / 60.0, 1)})
    write_json(rd / "meta.json", meta)
    return meta


def data_mismatch(p: P, declared: List[str], plan_data: str) -> str:
    if not declared:
        return "没有用 --data 声明用了哪些数据集，核对时无法确认是否和批准的方案一致。"
    missing = [x for x in declared if x.lower() not in plan_data.lower()]
    if missing:
        return "用了方案里没写的数据：%s。换数据集必须先问研究员。" % "、".join(missing)
    return ""


def list_runs(p: P, rid: Optional[str] = None) -> List[Dict[str, Any]]:
    out = []
    base = p.runs
    if not base.is_dir():
        return out
    pattern = "%s/E*/*/meta.json" % (norm_round(rid) if rid else "R*")
    for meta_path in sorted(base.glob(pattern)):
        meta = read_json(meta_path, {}) or {}
        if rid and meta.get("round") != norm_round(rid):
            continue
        pid = meta.get("pid") or meta.get("supervisor_pid")
        if meta.get("status") == "running" and pid:
            try:
                os.kill(int(pid), 0)
            except (OSError, ValueError):
                meta["status"] = "ended"
        meta["dir"] = str(meta_path.parent.relative_to(p.root))
        out.append(meta)
    return out
