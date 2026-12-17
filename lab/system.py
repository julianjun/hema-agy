"""Read-only resource snapshot for both CLI and dashboard."""
from __future__ import annotations

import csv
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from . import runs
from .core import P, now, read_text


def _gpus(active: List[dict]) -> List[dict]:
    fields = "index,name,memory.used,memory.total,memory.free,utilization.gpu,temperature.gpu"
    try:
        result = subprocess.run(["nvidia-smi", "--query-gpu=" + fields, "--format=csv,noheader,nounits"],
                                capture_output=True, text=True, timeout=3, check=True)
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return []
    cards = []
    for row in csv.reader(result.stdout.splitlines(), skipinitialspace=True):
        try:
            idx, name, used, total, free, util, temp = (s.strip() for s in row)
            index = int(idx)
            used, total, free = map(int, (used, total, free))
        except ValueError:
            continue
        assigned = [r for r in active if idx in (r["cuda"] or "").replace(" ", "").split(",")]
        load = int(util) if util.isdecimal() else None
        cards.append(dict(index=index, name=name, mem_used_mb=used, mem_total_mb=total,
                          mem_free_mb=free, util_pct=load, temp_c=int(temp) if temp.isdecimal() else None,
                          idle=load is not None and load < 15 and used < 2048 and not assigned,
                          active_runs=assigned))
    return cards


def _memory() -> dict:
    info = {}
    for line in read_text(Path("/proc/meminfo")).splitlines():
        key, _, value = line.partition(":")
        if key in ("MemTotal", "MemAvailable", "MemFree") and value.split() and value.split()[0].isdigit():
            info[key] = int(value.split()[0]) / 1024**2
    total = info.get("MemTotal", 0)
    available = info.get("MemAvailable", info.get("MemFree", 0))
    available = min(total, available)
    used = total - available
    return dict(total_gb=round(total, 1), available_gb=round(available, 1), used_gb=round(used, 1),
                used_pct=round(100 * used / total, 1) if total else None)


def system_status(p: P) -> Dict[str, Any]:
    keys = ("round", "exp", "run", "cuda", "started", "status", "pid", "dir", "minutes", "data")
    records = runs.list_runs(p)
    active = [{k: r.get(k) for k in keys} for r in records if r.get("status") == "running"]
    recent = sorted((r for r in records if r.get("status") in ("finished", "failed", "ended")),
                    key=lambda r: r.get("ended") or r.get("started", ""), reverse=True)[:12]
    try:
        cores = os.cpu_count() or 1
    except OSError:
        cores = 1
    try:
        one, five, fifteen = (round(v, 2) for v in os.getloadavg())
    except (OSError, AttributeError):
        one = five = fifteen = None
    cpu = dict(cores=cores, load_1m=one, load_5m=five, load_15m=fifteen,
               util_est_pct=min(100, round(100 * one / cores, 1)) if one is not None else None)
    return dict(timestamp=now(), gpus=_gpus(active), cpu=cpu, memory=_memory(), active_runs=active,
                recent_runs=[{k: r.get(k) for k in keys} for r in recent])


def render_resources(status: Dict[str, Any]) -> str:
    lines = ["算力概览 · " + status["timestamp"]]
    for gpu in status["gpus"]:
        lines.append("GPU {index} · {name}  显存 {mem_used_mb}/{mem_total_mb} MiB  利用率 {util}%  {state}".format(
            **gpu, util=gpu["util_pct"] if gpu["util_pct"] is not None else "—",
            state="空闲" if gpu["idle"] else ("状态未知" if gpu["util_pct"] is None else "忙碌")))
    if not status["gpus"]:
        lines.append("GPU 信息不可用")
    cpu, memory = status["cpu"], status["memory"]
    loads = " / ".join(str(cpu[k]) for k in ("load_1m", "load_5m", "load_15m"))
    lines.append("CPU %d 核 · 1/5/15 分钟负载 %s" % (cpu["cores"], loads if cpu["load_1m"] is not None else "未知"))
    lines.append("内存可用 {available_gb}/{total_gb} GiB".format(**memory) if memory["total_gb"] else "内存信息不可用")
    lines.append("正在运行的 lab run · %d" % len(status["active_runs"]))
    for run in status["active_runs"]:
        lines.append("  {round} {exp} {run}  [GPU {binding}]  {started}".format(**run, binding=run["cuda"] or "未指定"))
    return "\n".join(lines)
