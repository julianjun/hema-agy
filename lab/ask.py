"""One assistant asking the other, on the server, with a record of every call.

    Gemini (agy)  ──lab ask codex search|review|check|"问题"──▶  Codex (codex exec)
    Codex         ──lab ask gemini observe|explain|"问题"────▶  Gemini (agy -p)   ← capped per round

Rules enforced here, not just written down:
* Carbon is never used: refused when resolving, when overridden, and flagged if agy reports it.
* No silent fallback to another model or to the other assistant.  If agy fails, runs out of
  quota, or has actions denied in headless mode (agy exits 0 and only warns on stderr), the call
  is reported as failed/partial and nothing is written in Gemini's name.
* Calls made by an assistant to Gemini are capped per round (lab.json gemini.calls_from_codex_per_round).
* Codex reviews in a fresh thread every time (independent of earlier rounds).
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .core import (P, LabError, atomic_write, join_front, load_config, norm_item, norm_round, now,
                   read_json, read_jsonl, read_text, running_under_agent, short, split_front, stamp,
                   write_json)
from . import rounds

SKILLS = ".agents/skills"


# ── locating binaries and models ────────────────────────────────────────────

def which(binary: str) -> Optional[str]:
    found = shutil.which(binary)
    if found:
        return found
    for cand in (Path.home() / ".local/bin" / binary, Path.home() / ".local/node/bin" / binary):
        if cand.is_file() and os.access(str(cand), os.X_OK):
            return str(cand)
    return None


def forbidden(cfg: Dict[str, Any], model: str) -> bool:
    # agy 1.5.32 advertises this unqualified ID as "Orchestrator (Carbon)".
    name = (model or "").strip().lower()
    return ("carbon" in name or name == "gemini-pro-orchestrator" or
            any(word.lower() in name for word in cfg["gemini"].get("forbidden_models", [])))


def _ver_key(s: str):
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", s)]


def pick(patterns: List[str], available: Optional[List[str]]) -> Optional[str]:
    for pat in patterns:
        if available:
            hits = sorted([m for m in available if fnmatch.fnmatch(m.lower(), pat.lower())], key=_ver_key, reverse=True)
            if hits:
                return hits[0]
        elif not any(ch in pat for ch in "*?["):
            return pat
    return None


def help_text(binary: str) -> str:
    try:
        return subprocess.run([binary, "--help"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, timeout=20).stdout or ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def agy_models(p: P, binary: str) -> Optional[List[str]]:
    cache = p.local / "cache" / "agy_models.json"
    data = read_json(cache)
    if data and time.time() - data.get("t", 0) < 6 * 3600 and data.get("bin") == binary:
        # Older caches kept the display label as part of the ID.
        return parse_model_list("\n".join(data.get("models") or [])) or None
    try:
        out = subprocess.run([binary, "models"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    models = parse_model_list(out.stdout)
    write_json(cache, {"t": time.time(), "bin": binary, "models": models})
    return models or None


def parse_model_list(text: str) -> List[str]:
    text = (text or "").strip()
    try:
        data = json.loads(text)
        items = data.get("models", data) if isinstance(data, dict) else data
        return [str(i.get("id") or i.get("slug") or i.get("name")) if isinstance(i, dict) else str(i)
                for i in items if i]
    except (ValueError, AttributeError, TypeError):
        pass
    out = []
    for line in text.splitlines():
        line = line.strip().split("\t", 1)[0].strip()
        if not line or line.endswith(":") or line.endswith("：") or re.match(r"(fetching available models|available|models?\b|可用)", line, re.I):
            continue
        # drop bullets / numbering and trailing markers such as [default], (current), ← current, *
        line = re.sub(r"^([-*•>]|\d+[.)])\s+", "", line)
        line = re.sub(r"\s*(\[[^\]]*\]|\((current|default|当前|默认)\)|←.*|\*)\s*$", "", line, flags=re.I).strip()
        if line and re.search(r"[A-Za-z]", line) and len(line) <= 80:
            out.append(line)
    return list(dict.fromkeys(out))


def codex_models() -> Optional[List[str]]:
    home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    found: List[str] = []
    data = read_json(home / "models_cache.json")
    if isinstance(data, dict):
        for item in data.get("models") or []:
            if isinstance(item, dict) and item.get("slug"):
                found.append(str(item["slug"]))
    for m in re.finditer(r'^\s*model\s*=\s*"([^"]+)"', read_text(home / "config.toml"), re.M):
        found.append(m.group(1))
    return list(dict.fromkeys(found)) or None


def _neon_profile(model: str, effort: str) -> bool:
    # Never let *high* pick XHigh, or the broad fallback select an orchestrator.
    words = re.split(r"[^a-z0-9]+", model.lower())
    levels = set(words) & {"none", "low", "medium", "high", "xhigh", "max"}
    return "neon" in words and "orchestrator" not in words and (not levels or not effort or levels == {effort})


def resolve(p: P, cli: str, job: str = "default") -> Dict[str, Any]:
    cfg = load_config(p)
    c = cfg[cli]
    prof = c.get(job) or c["default"]
    binary = os.environ.get("LAB_%s_BIN" % cli.upper()) or c.get("bin", "agy" if cli == "gemini" else "codex")
    exe = which(binary) or binary
    env_model = os.environ.get("LAB_%s_MODEL" % cli.upper()) if job == "default" else \
        os.environ.get("LAB_%s_%s_MODEL" % (cli.upper(), job.upper()))
    model = env_model or prof.get("model")
    source = "env" if env_model else ("lab.json" if model else "auto")
    if not model:
        avail = agy_models(p, exe) if cli == "gemini" else codex_models()
        if cli == "gemini" and avail:
            avail = [name for name in avail if _neon_profile(name, prof.get("effort", "")) and not forbidden(cfg, name)]
        model = pick(list(prof.get("models") or []), avail)
        if not model:
            raise LabError("找不到合适的%s模型（按 %s 匹配）。请在 lab.json 的 %s.%s.model 里写死模型名，"
                           "或运行 `lab doctor` 查看可用模型。" % ("Gemini" if cli == "gemini" else "Codex",
                                                         prof.get("models"), cli, job))
    if forbidden(cfg, model):
        raise LabError("模型 %s 属于禁用的 Carbon 系列：任何情况下都不用。" % model)
    if cli == "gemini" and not _neon_profile(model, prof.get("effort", "")):
        raise LabError("无法确认 %s 是指定档位的 Neon，已停止，未调用 agy。" % model)
    return {"cli": cli, "job": job, "bin": exe, "model": model, "effort": prof.get("effort", ""),
            "source": source, "timeout": float(c.get("timeout_sec", 1800))}


# ── running the CLIs ────────────────────────────────────────────────────────

DENY_RE = re.compile(r"(denied|not allowed|requires? (approval|permission)|permission (required|denied)|"
                     r"approval required|soft[- ]?den|skipp(ed|ing) (tool|action|command)|blocked by polic)", re.I)
CUT_RE = re.compile(r"(print[- ]?timeout|timed? ?out|deadline exceeded|partial (output|response)|truncat|超时)", re.I)
QUOTA_RE = re.compile(r"(quota|rate limit|resource[_ ]exhausted|429|usage limit|too many requests|额度)", re.I)
AUTH_RE = re.compile(r"(not (logged|signed) in|login required|unauthori[sz]ed|\b401\b|authenticat)", re.I)


def _run(argv: List[str], stdin: Optional[str], timeout: float, cwd: Path, env: Dict[str, str]) -> Dict[str, Any]:
    t0 = time.time()
    try:
        proc = subprocess.run(argv, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                              timeout=timeout, cwd=str(cwd), env=env)
        return {"code": proc.returncode, "out": proc.stdout or "", "err": proc.stderr or "",
                "sec": round(time.time() - t0, 1)}
    except FileNotFoundError:
        return {"code": None, "out": "", "err": "找不到命令 %s" % argv[0], "sec": 0, "missing": True}
    except subprocess.TimeoutExpired as exc:
        return {"code": None, "out": exc.stdout or "" if isinstance(exc.stdout, str) else "", "err": "超时",
                "sec": round(time.time() - t0, 1), "timeout": True}


def _find_keys(obj: Any, pred) -> List[Any]:
    hits = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if pred(str(k)) and v:
                hits.append(v)
            hits += _find_keys(v, pred)
    elif isinstance(obj, list):
        for v in obj:
            hits += _find_keys(v, pred)
    return hits


def run_gemini(p: P, prompt: str, job: str, call_dir: Path) -> Dict[str, Any]:
    m = resolve(p, "gemini", "plan" if job in ("plan", "respond") else "default")
    caps = help_text(m["bin"])
    prompt_file = call_dir / "prompt.md"
    atomic_write(prompt_file, prompt)
    argv = [m["bin"]]
    use_stdin = None
    transport = load_config(p)["gemini"].get("transport", "auto")
    if transport == "auto":
        transport = "stream-json" if "--input-format" in caps else "print-json"
    if transport == "stream-json":
        argv += ["--input-format", "stream-json", "--output-format", "stream-json"]
        use_stdin = json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"
    else:
        text = prompt if len(prompt.encode("utf-8")) < 100_000 else \
            "请完整阅读文件 %s（这就是本次请求的全部内容），然后按要求作答。" % prompt_file
        argv += ["-p", text, "--output-format", "json"]
    if "--model" not in caps:
        raise LabError("无法确认 agy 支持 --model，已停止，避免使用默认模型。")
    argv += ["--model", m["model"]]
    if m["effort"] and "--effort" in caps:   # on some agy versions the effort is part of the model name
        argv += ["--effort", m["effort"]]
    if "--print-timeout" in caps:            # older agy stops after 5 min and exits 0 with a partial answer
        argv += ["--print-timeout", "%dm" % max(1, int(m["timeout"] // 60))]
    ro = load_config(p)["gemini"].get("readonly_args")
    if ro is not None:
        if any(arg.split("=", 1)[0] in ("--model", "--effort", "--settings", "--agent") for arg in ro):
            raise LabError("readonly_args 不能覆盖已核对的 Gemini 模型和档位。")
        argv += list(ro)
    elif "--mode" in caps:
        argv += ["--mode", "plan"]  # read-only: Gemini answers, the bridge writes the file
    if "--sandbox" in caps:
        argv.append("--sandbox")
    # agy 1.5.32 ignores plan mode when slash command expansion is disabled.
    if "--mode" in argv or any(arg.startswith("--mode=") for arg in argv):
        if "--disable-slash-commands" in argv:
            raise LabError("agy 的 --disable-slash-commands 会使 --mode 失效，请检查 readonly_args。")
    elif "--disable-slash-commands" in caps:
        argv.append("--disable-slash-commands")
    env = dict(os.environ, LAB_AGENT="gemini")
    r = _run(argv, use_stdin, m["timeout"], p.root, env)
    atomic_write(call_dir / "stdout.txt", r["out"])
    atomic_write(call_dir / "stderr.txt", r["err"])
    answer, reported, denials, err = "", "", [], ""
    events: List[Any] = []
    for line in r["out"].splitlines() if use_stdin else [r["out"]]:
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    for ev in events:
        if not isinstance(ev, dict):
            continue
        res = ev.get("result") if isinstance(ev.get("result"), dict) else ev
        answer = str(res.get("response") or res.get("text") or res.get("output") or
                     (ev.get("result") if isinstance(ev.get("result"), str) else "") or answer)
        reported = str((ev.get("init") or {}).get("model") or ev.get("model") or res.get("model") or reported)
        if ev.get("error") or (res.get("status") not in (None, "SUCCESS", "success", "ok")):
            err = str(ev.get("error") or res.get("error") or "agy 报告失败：%s" % res.get("status"))
        denials += [str(x) for x in _find_keys(ev, lambda k: "denied" in k.lower() or "denial" in k.lower())]
    if not events and r["out"].strip() and r["code"] == 0:
        answer = r["out"].strip()
    denials += [ln.strip() for ln in r["err"].splitlines() if DENY_RE.search(ln)]
    status = "ok"
    if r.get("missing"):
        status, err = "unavailable", "没装 agy，或不在 PATH 上。"
    elif r.get("timeout"):
        status, err = "timeout", "agy 超过 %d 秒没回答。" % m["timeout"]
    elif err or r["code"] not in (0, None) or not answer.strip():
        status = "failed"
        tail = short(r["err"], 400)
        if QUOTA_RE.search(err + r["err"]):
            err = "Gemini 额度用完或被限流：%s" % (tail or err)
        elif AUTH_RE.search(err + r["err"]):
            err = "agy 没登录：请在你自己的终端运行 agy 登录。%s" % tail
        elif not answer.strip():
            err = err or "agy 退出码 %s，但没有给出任何回答（非终端环境下 agy 可能吞掉输出）。%s" % (r["code"], tail)
    if status == "ok" and CUT_RE.search(r["err"]):
        status = "timeout"
        err = "agy 说它到时间就停了，回答可能只有一半，这次不写入：%s" % short(r["err"], 300)
    if status == "ok" and denials:
        status = "partial"
    if reported and forbidden(load_config(p), reported):
        status, err = "failed", "agy 报告实际用的是 %s（Carbon）。这次结果作废，请检查 agy 设置。" % reported
        answer = ""
    if reported and reported != m["model"] and not forbidden(load_config(p), reported):
        status, err, answer = "failed", "agy 实际回报 %s，和指定的 %s 不符，结果未采用。" % (reported, m["model"]), ""
    return {"status": status, "answer": answer, "error": err, "denials": denials[:10], "model": m["model"],
            "reported_model": reported, "effort": m["effort"], "sec": r["sec"], "transport": transport}


def run_codex(p: P, prompt: str, job: str, call_dir: Path, resume: Optional[str] = None) -> Dict[str, Any]:
    m = resolve(p, "codex", "search" if job == "search" else "default")
    cfg = load_config(p)
    last = call_dir / ("last%s.md" % ("-retry" if resume else ""))
    argv = [m["bin"], "exec"]
    if resume:
        argv += ["resume", resume]
    argv += ["--json", "--skip-git-repo-check"]
    if job == "search":
        sandbox_args = ["--sandbox", "workspace-write", "-c", "sandbox_workspace_write.network_access=true"]
        sandbox_args += list(cfg["codex"].get("search_args") or [])
    else:
        sandbox_args = ["--sandbox", "read-only"]
        if job in ("ask", "review"):  # review checks what the cited papers really say
            sandbox_args += list(cfg["codex"].get("search_args") or [])
    if resume:
        argv += ["-c", 'sandbox_mode="%s"' % ("workspace-write" if job == "search" else "read-only")]
    else:
        argv += ["--cd", str(p.root)] + sandbox_args
    argv += ["-m", m["model"]]
    if m["effort"]:
        argv += ["-c", 'model_reasoning_effort="%s"' % m["effort"]]
    argv += ["--output-last-message", str(last), "-"]
    env = dict(os.environ, LAB_AGENT="codex")
    atomic_write(call_dir / ("prompt%s.md" % ("-retry" if resume else "")), prompt)
    r = _run(argv, prompt, m["timeout"], p.root, env)
    atomic_write(call_dir / "events.jsonl", r["out"])
    atomic_write(call_dir / "stderr.txt", r["err"])
    thread, err, done = None, "", False
    for line in r["out"].splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type", "")
        if t == "thread.started":
            thread = ev.get("thread_id")
        elif t == "turn.completed":
            done = True
        elif t in ("turn.failed", "error"):
            err = ((ev.get("error") or {}).get("message") if isinstance(ev.get("error"), dict) else None) \
                or ev.get("message") or "Codex 这一轮失败了"
    answer = read_text(last).strip()
    status = "ok" if answer and not err and done and r["code"] == 0 else "failed"
    if r.get("missing"):
        status, err = "unavailable", "没装 codex，或不在 PATH 上。"
    elif r.get("timeout"):
        status, err = "timeout", "Codex 超过 %d 秒没完成。" % m["timeout"]
    elif status == "failed" and not err:
        err = "codex 退出码 %s，没有最终回答。%s" % (r["code"], short(r["err"], 400))
    return {"status": status, "answer": answer, "error": err, "thread": thread, "model": m["model"],
            "effort": m["effort"], "sec": r["sec"], "completed": done}


# ── call bookkeeping and caps ───────────────────────────────────────────────

def _call_dir(p: P, cli: str, job: str, rid: Optional[str]) -> Path:
    base = "%s-%s-%s%s" % (stamp(), cli, job, ("-" + rid) if rid else "")
    p.calls.mkdir(parents=True, exist_ok=True)
    for n in range(1, 1000):
        d = p.calls / (base if n == 1 else "%s-%d" % (base, n))
        try:
            d.mkdir()
            return d
        except FileExistsError:
            continue
    raise LabError("调用记录目录太多：%s" % p.calls)


def _log(p: P, row: Dict[str, Any]) -> None:
    path = p.local / "calls.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def calls(p: P) -> List[Dict[str, Any]]:
    return read_jsonl(p.local / "calls.jsonl")


def check_gemini_cap(p: P, rid: Optional[str]) -> None:
    if not running_under_agent():
        return  # the researcher typed it: their quota, their call
    cap = int(load_config(p)["gemini"].get("calls_from_codex_per_round", 2))
    used = [c for c in calls(p) if c.get("cli") == "gemini" and c.get("by") == "assistant"
            and c.get("round") == rid and c.get("status") in ("ok", "partial", "failed", "timeout", "unavailable", "incomplete")]
    if len(used) >= cap:
        raise LabError("这一轮由助手发起的 Gemini 调用已经 %d 次（上限 %d）。Gemini 额度紧，"
                       "请研究员自己在 agy 里继续，或在 lab.json 调高上限。" % (len(used), cap))


# ── jobs ────────────────────────────────────────────────────────────────────

def _skill(name: str, p: P) -> str:
    return read_text(p.root / SKILLS / name / "SKILL.md")


def _files_block(p: P, paths: List[Path]) -> str:
    out = []
    for path in paths:
        if path.is_file():
            out.append("=== 文件：%s ===\n%s" % (path.relative_to(p.root), read_text(path).strip()))
    return "\n\n".join(out)


def _stamp_md(answer: str, meta: Dict[str, Any]) -> str:
    old, body = split_front(answer.strip() + "\n")
    merged = dict(old)
    merged.update(meta)
    return join_front(merged, body)


def _idea_path(p: P, key: str) -> Optional[Path]:
    m = re.fullmatch(r"[Ii]0*(\d+)", str(key or "").strip())
    return (p.ideas / ("I%03d.md" % int(m.group(1)))) if m else None


def search_target(p: P, key: str) -> Tuple[str, Path, Path]:
    """(key, brief, output) for a round (search_brief.md → search.md) or an idea (I001.md → I001.search.md)."""
    idea = _idea_path(p, key)
    if idea is not None:
        if not idea.is_file():
            raise LabError("没有这个 idea 文件：%s（先由 Gemini 写 idea 描述）" % idea.relative_to(p.root))
        return idea.stem, idea, idea.with_name(idea.stem + ".search.md")
    rid = norm_round(key)
    d = p.round_dir(rid)
    return rid, d / "search_brief.md", d / "search.md"


def _replace_tail(body, heading, content):
    """Keep non-O sections when merging individual checks and final replies."""
    if not content:
        return body
    block = re.compile(r"^##[ \t]+%s[^\n]*\n.*?(?=^##[ \t]|\Z)" % heading, re.M | re.S)
    replacement = "## %s\n\n%s\n\n" % (heading, content.strip())
    if block.search(body):
        return block.sub(lambda _: replacement, body, count=1)
    return body.rstrip() + "\n\n" + replacement


def _merge_sections(old, answer, ids):
    """Replace only requested O sections, leaving earlier work and its wording intact."""
    meta, body = split_front(old)
    for oid in ids:
        block = re.compile(r"^##[ \t]+" + re.escape(oid) + r"\b.*?(?=^##[ \t]|\Z)", re.M | re.S)
        found = block.search(answer)
        if not found:
            continue
        text = found.group().rstrip() + "\n\n"
        if block.search(body):
            body = block.sub(lambda _: text, body)
        else:
            body = body.rstrip() + "\n\n" + text
    missed = rounds.parse_check_missed(answer)
    if missed:
        prior = rounds.parse_check_missed(old)
        if rounds.candidate_ids(old):
            # Later batches must not erase previously reviewed candidates.
            blocks = re.split(r"(?=^###[ \t]+M\d+\b)", missed, flags=re.M)
            extra = [b for b in blocks if b.startswith("### ") and b.strip() not in prior]
            missed = "\n\n".join([prior, *extra])
        body = _replace_tail(body, "可能漏掉的线索", missed)
    reply = rounds.parse_reply(answer)
    if reply["missed"]:
        rows = rounds.decision_rows(rounds.parse_reply(old)["missed"])
        rows.update(rounds.decision_rows(reply["missed"]))
        if rows:
            decisions = "| 候选 | 取舍 | 理由 |\n|---|---|---|\n" + "\n".join(rows.values())
            body = _replace_tail(body, "对 Codex 补充候选的取舍", decisions)
    body = _replace_tail(body, "给研究员的话", reply["note"])
    return join_front(meta, body)


def ask_codex(p: P, job: str, rid: Optional[str] = None, question: str = "", by: Optional[str] = None) -> Dict[str, Any]:
    by = by or ("assistant" if running_under_agent() else "researcher")
    d = p.round_dir(rid) if rid and job != "search" else None
    rel = lambda x: str(x.relative_to(p.root))  # noqa: E731
    target: Optional[Path] = None
    extra_meta: Dict[str, Any] = {}
    recall_key = ""
    if job == "review":
        plan_path = d / "plan.md"
        if not plan_path.is_file():
            raise LabError("%s 还没有方案。" % rid)
        plan = rounds.parse_plan(read_text(plan_path))
        if plan["version"] >= 2:
            raise LabError("方案已经是第二版：两边最多来回两轮，不再审稿。请研究员直接拍板。")
        shutil.copyfile(plan_path, d / "plan.v1.md")
        target = d / "review.md"
        extra_meta = {"plan_version": plan["version"]}
        prompt = ("你是 Codex，负责审方案。按技能 %s/lab-review/SKILL.md 和 guides/rigor.md 审 %s。"
                  "先读 research/BRIEF.md、%s、research/datasets/ 里相关的数据集笔记%s。"
                  "你最大的价值是**核实**：方案里提到的论文到底怎么做的（用联网搜索读原文的实验部分）、"
                  "数据集实际有多少、预期的量级和文献对不对得上；需要时运行只读命令核实服务器上的事实。"
                  "Gemini 会记错，你要用证据指出来，并给出怎么改。"
                  "你的**最终回答就是 review.md 的完整内容**（Markdown，从 `# ` 标题开始），不要写任何文件。"
                  % (SKILLS, rel(plan_path), rel(d / "ask.md"),
                     ("、%s（之前的检索结果）" % rel(d / "search.md")) if (d / "search.md").is_file() else ""))
    elif job == "search":
        key, brief, target = search_target(p, rid or "")
        recall_key = key
        if not brief.is_file():
            raise LabError("先由 Gemini 写 %s（要查哪些方向、哪些相邻领域、要读多深）。" % rel(brief))
        if key.startswith("R"):
            errors, _ = rounds.lint_brief(read_text(brief))
            if errors:
                raise LabError("检索任务还不够清楚，Codex 容易搜偏。请 Gemini 先补上：\n- " + "\n- ".join(errors))
            what = "完成 %s 里的检索任务" % rel(brief)
        else:
            what = "按技能里「查撞车」一节，查 %s 描述的 idea 有没有人做过、最接近的工作是哪些" % rel(brief)
        prompt = ("你是 Codex，负责检索苦力。按技能 %s/lab-search/SKILL.md 和 guides/reading.md %s。"
                  "先用 `./bin/lab lit local` 查我们以前读过的，再用联网搜索、`./bin/lab papers`（离线顶会题录）和 "
                  "`./bin/lab lit`。你的**最终回答就是 %s 的完整内容**，不要写任何课题文件。"
                  % (SKILLS, what, target.name))
        rid = key if key.startswith("R") else None
    elif job == "check":
        if not (d / "observations.md").is_file():
            raise LabError("%s 还没有 Gemini 的观察。" % rid)
        target = d / "check.md"
        pending = [o for o, state in rounds.observation_states(d).items() if state["code"] == "check"]
        if not pending:
            raise LabError("没有需要核对的观察，未调用 Codex。")
        prompt = "只核对 %s。缺材料和暂不能解释原因分开写，探索性猜想不必证明。\n" % "、".join(pending)
        prompt += ("你是 Codex，负责核对。按技能 %s/lab-check/SKILL.md 核对 %s 里的指定观察："
                  "只查数字有没有读错、是不是 bug、说法有没有超出证据。只标注，不删除，不评价值不值得。"
                  "标 ? 的地方必须写清为什么查不了、要什么才能查。"
                  "同时在核对原始输出时顺手扫一眼有没有执笔方漏掉的显著数据反常，若有则在文末「## 可能漏掉的线索」列 1–3 条客观候选（没有就写「无明显遗漏」），交由执笔方判断取舍。"
                  "原始输出在 runs/%s/ 下（看 meta.json、log.txt 和结果文件，不要只看 results.md）。"
                  "你的**最终回答就是 check.md 的完整内容**，不要写任何文件。"
                  % (SKILLS, rel(d / "observations.md"), rid))
        used = rounds.candidate_ids(read_text(target))
        if used:
            prompt += "已用候选编号 %s。只写新增候选，从 M%d 起，不重复旧编号。" % (
                "、".join(used), max(int(m[1:]) for m in used) + 1)
    elif job == "ask":
        if not question.strip():
            raise LabError("写上要问 Codex 的问题。")
        prompt = ("你是 Codex。只读，不要改任何文件。用中文、先给结论、简短回答（不超过 30 行）。"
                  "区分你核实过的事实和推断。\n\n问题：%s" % question.strip())
    else:
        raise LabError("Codex 能接的活：review（审方案）、search（检索，R00x 或 I00x）、check（核对观察）、或直接提问。")
    cd = _call_dir(p, "codex", job, rid or recall_key or None)
    res = run_codex(p, prompt, job, cd)
    lint_msgs: List[str] = []
    if res["status"] == "ok" and job == "review":
        lint_msgs = rounds.lint_review(p, res["answer"])
        if lint_msgs and res.get("thread"):
            fix = ("格式要求没满足：\n- " + "\n- ".join(lint_msgs) +
                   "\n请按要求改好，最终回答只给修改后的完整 review.md。")
            res2 = run_codex(p, fix, job, cd, resume=res["thread"])
            if res2["status"] == "ok":
                res["answer"] = res2["answer"]
                lint_msgs = rounds.lint_review(p, res2["answer"])
    if res["status"] == "ok" and job == "check":
        obs = rounds.parse_observations(read_text(d / "observations.md"))
        obs["items"] = [o for o in obs["items"] if o["id"] in pending]
        lint_msgs = rounds.lint_check(obs, rounds.parse_check(res["answer"]))
        if lint_msgs and res.get("thread"):
            fix = ("还差这些：\n- " + "\n- ".join(lint_msgs) + "\n请补好，最终回答只给完整的 check.md。")
            res2 = run_codex(p, fix, job, cd, resume=res["thread"])
            if res2["status"] == "ok":
                # A correction may omit previously good entries, keep them.
                fixed = rounds.parse_check(res2["answer"])
                corrected = [o["id"] for o in obs["items"] if not rounds.lint_check({"items": [o]}, fixed)]
                res["answer"] = _merge_sections(res["answer"], res2["answer"], corrected)
                lint_msgs = rounds.lint_check(obs, rounds.parse_check(res["answer"]))
        parsed = rounds.parse_check(res["answer"])
        valid = [o["id"] for o in obs["items"] if not rounds.lint_check({"items": [o]}, parsed)]
        if valid:
            res["answer"] = _merge_sections(read_text(target) or "# 核对", res["answer"], valid)
        else:
            target = None
    if lint_msgs:
        res.update(status="incomplete", error="；".join(lint_msgs))
    recall = None
    if res["status"] == "ok" and job == "search":
        recall = rounds.recall_report(p, recall_key, res["answer"])
        if recall:
            res["answer"] = res["answer"].rstrip() + "\n\n## 召回检查（lab 自动对照，Codex 事先看不到清单）\n\n- %s\n" \
                % rounds.describe_recall(recall)
    row = {"at": now(), "cli": "codex", "job": job, "round": rid or recall_key or None, "by": by,
           "status": res["status"], "model": res["model"], "effort": res["effort"], "sec": res["sec"],
           "dir": rel(cd), "error": res.get("error", "")}
    if (res["status"] == "ok" or (job == "check" and res["status"] == "incomplete")) and target is not None:
        meta = {"round": rid or recall_key, "author": "codex", "model": res["model"], "via": "lab ask %s" % cd.name,
                "at": now()}
        meta.update(extra_meta)
        atomic_write(target, _stamp_md(res["answer"], meta))
        row["wrote"] = rel(target)
    row["lint"] = lint_msgs
    if recall:
        row["recall"] = "%d/%d" % (len(recall["found"]), recall["total"])
    _log(p, row)
    res.update({"target": row.get("wrote"), "lint": lint_msgs, "dir": rel(cd), "recall": recall})
    return res


def ask_gemini(p: P, job: str, rid: Optional[str] = None, question: str = "", exps: Optional[List[str]] = None,
               by: Optional[str] = None) -> Dict[str, Any]:
    by = by or ("assistant" if running_under_agent() else "researcher")
    if rid:
        rid = norm_round(rid)
    check_gemini_cap(p, rid)
    d = p.round_dir(rid) if rid else None
    rel = lambda x: str(x.relative_to(p.root))  # noqa: E731
    target: Optional[Path] = None
    mode = "w"
    ctx: List[Path] = [p.brief]
    material = ""
    if job == "observe":
        if not (d / "results.md").is_file():
            raise LabError("%s 还没有结果。" % rid)
        target = d / "observations.md"
        skill = _skill("lab-results", p).split("## 回应核对")[0].split("## 写 observations.md")[0] + "\n每条用 ## O编号 · 标题，写所见、与预期的差异、解释的可能性、把握和 - **涉及**：E编号。没有发现就写 ## 这轮没发现反常 并说明看过什么。"
        ctx.append(p.root / "guides" / "surprise.md")
        results = rounds.ready_results(p, rid)
        original = read_text(target)
        old = rounds.parse_observations(original)
        if not rounds.unseen(results, old):
            raise LabError("没有新完成的已批准结果，未调用 Gemini。")
        material = rounds.facts(p, rid, results)
        task = "独立查看 %s 的新增结果，按给定起始编号只写新观察。没有反常请直说。仅凭所附事实，不假装看过图。" % rid
    elif job == "reply":
        pending = [o for o, st in rounds.observation_states(d).items() if st["code"] == "reply"]
        if not pending:
            raise LabError("没有已核对且待回应的观察，未调用 Gemini。")
        target = d / "reply.md"
        skill = _skill("lab-results", p)
        original = read_text(target)
        ctx += [d / "observations.md", d / "results.md", d / "check.md", target]
        material = "逐项处理 M 候选，用新 O 编号升格。保留已定稿编号，说明图表出处，不假装已亲眼看过未附的图。"
        task = "回应 %s 的 %s，按技能写 reply.md。核对意见只是参考，保留独立判断。" % (rid, "、".join(pending))
    elif job == "explain":
        target = d / "explain.md"
        mode = "a"
        skill = _skill("lab-plan", p)
        ids = [norm_item(e, "E") for e in (exps or [])]
        ap = rounds.load_approval(p, rid)
        notes = "；".join("%s：%s" % (e, ap.get("items", {}).get(e, {}).get("note", "")) for e in ids)
        ctx += [d / "ask.md", d / "plan.md"]
        task = ("研究员没看懂 %s 的 %s（研究员的留言：%s）。按技能里「讲解」一节，用大白话重新讲这几个实验，"
                "只讲解、不改方案。最终回答是要追加到 explain.md 的一段（以 `## 讲解 %s` 开头）。"
                % (rid, "、".join(ids), notes or "无", "、".join(ids)))
    elif job == "ask":
        if not question.strip():
            raise LabError("写上要问 Gemini 的问题。")
        skill = ""
        task = "问题：%s\n用中文、说人话、先给结论，不超过 40 行。凭记忆说的论文要标「凭记忆，未核实」。" % question.strip()
    else:
        raise LabError("通过命令请 Gemini 做的只有：observe（读结果）、reply（回应核对）、explain（讲解）、或直接提问。"
                       "出方案请研究员在 agy 里直接和 Gemini 说（交互式更省额度也更准）。")
    prompt = ("你是 Gemini（Antigravity），在本课题里负责听懂研究员、出方案、读结果找意外。"
              "下面已经内联了你需要的全部材料：**不要读文件、不要运行命令**（无人值守模式下这些动作会被拒绝）。"
              "如果还缺材料，在回答末尾列出来即可。\n\n## 你的任务\n%s\n\n%s\n\n## 材料\n%s"
              % (task, ("## 技能说明\n" + skill) if skill else "", _files_block(p, ctx)))
    prompt += "\n\n" + material
    cd = _call_dir(p, "gemini", job, rid)
    res = run_gemini(p, prompt, job, cd)
    row = {"at": now(), "cli": "gemini", "job": job, "round": rid, "by": by, "status": res["status"],
           "model": res["model"], "reported_model": res.get("reported_model"), "effort": res["effort"],
           "sec": res["sec"], "dir": rel(cd), "error": res.get("error", ""), "denials": res.get("denials")}
    valid = []
    if res["status"] == "ok" and job == "observe" and read_text(target) != original:
        res.update(status="incomplete", error="等待期间观察已更新。保留两份原文，请核对调用目录。")
    if res["status"] == "ok" and job == "observe":
        incoming = rounds.parse_observations(res["answer"])
        seen_ids = {o["id"] for o in old["items"]}
        seen_ids.update(rounds.parse_reply(read_text(d / "reply.md"))["items"])
        new_ids = [o["id"] for o in incoming["items"]]
        if ((not new_ids and not incoming["nothing"]) or seen_ids.intersection(new_ids)
                or len(set(new_ids)) != len(new_ids) or any(not o["text"].strip() for o in incoming["items"])):
            res.update(status="incomplete", error="没有可用观察、未写明无反常或编号重复。原文保存在本次调用目录。")
        elif old["body"]:
            res["answer"] = old["body"].rstrip() + "\n\n" + re.sub(r"^# [^\n]*\n", "", incoming["body"].lstrip())
    if res["status"] == "ok" and job == "reply":
        parsed = rounds.parse_reply(res["answer"])
        old_ids = set(rounds.parse_reply(original)["items"])
        old_ids.update(o["id"] for o in rounds.parse_observations(read_text(d / "observations.md"))["items"])
        promoted = [oid for oid in parsed["items"] if oid not in old_ids]
        states = rounds.observation_states(d, res["answer"])
        valid = [oid for oid in parsed["items"] if (oid in pending or oid in promoted)
                 and states.get(oid, {}).get("code") == "curate"]
        if read_text(target) != original or set(promoted) - set(valid):
            valid = []
            reason = "等待期间终稿已更新" if read_text(target) != original else "升格发现缺完整终稿或涉及实验"
            res.update(status="incomplete", error=reason + "，未覆盖。原文在调用目录。")
        else:
            res["answer"] = _merge_sections(original or "# 回应核对", res["answer"], valid)
            remaining = rounds.observation_states(d, res["answer"])
            gaps = [gap for oid in pending + promoted for gap in remaining.get(oid, {}).get("gaps", [])]
            if gaps:
                res.update(status="incomplete", error="还有条目缺完整终稿或候选取舍。" + "；".join(gaps))
    row.update(status=res["status"], error=res.get("error", ""))
    if target is not None and (res["status"] == "ok" or (job == "reply" and res["status"] == "incomplete" and valid)):
        if mode == "a":
            old = read_text(target)
            atomic_write(target, (old.rstrip() + "\n\n" if old.strip() else "# %s 讲解\n\n" % rid) + res["answer"].strip()
                         + "\n\n<!-- by gemini %s via lab ask %s -->\n" % (res["model"], cd.name))
        else:
            meta = {"round": rid, "author": "gemini", "model": res["model"], "via": "lab ask %s" % cd.name, "at": now()}
            if job == "observe":
                meta["seen"] = " ".join(rounds.result_tags(results).values())
            atomic_write(target, _stamp_md(res["answer"], meta))
        row["wrote"] = rel(target)
    _log(p, row)
    res.update({"target": row.get("wrote"), "dir": rel(cd)})
    return res


def describe(res: Dict[str, Any], who: str) -> str:
    lines = []
    if res["status"] == "ok":
        lines.append("%s 完成（%s，%.0f 秒）。" % (who, res["model"], res["sec"]))
    elif res["status"] == "partial":
        lines.append("⚠️ %s 给了回答，但有动作被拒绝，它可能没看到全部材料：" % who)
        lines += ["   · " + short(x, 160) for x in res.get("denials", [])[:5]]
    else:
        lines.append("❌ %s 没有完成：%s" % (who, res.get("error") or res["status"]))
        if who == "Gemini":
            lines.append("按规矩不能让 Codex 代写 Gemini 的部分。请研究员稍后在 agy 里继续，或换个时间再试。")
    if res.get("target"):
        lines.append("已写入 %s" % res["target"])
    for m in res.get("lint") or []:
        lines.append("仍需补充的条目 %s" % m)
    if res.get("recall"):
        lines.append(rounds.describe_recall(res["recall"]))
    lines.append("调用记录：%s" % res.get("dir", ""))
    return "\n".join(lines)


def interactive_argv(p: P, cli: str, deep: bool = False) -> List[str]:
    if cli == "claude":
        if deep or running_under_agent():
            raise LabError("Claude 只供研究员本人在终端用 lab open claude 启动，仅限 Opus 5.5 Medium。")
        cfg = load_config(p)
        exe = which(cfg["gemini"].get("bin", "agy"))
        model = "claude-opus-5-5-medium"
        if not exe or forbidden(cfg, model) or model not in (agy_models(p, exe) or []):
            raise LabError("当前 agy 未列出 Claude Opus 5.5 Medium，已停止，不会换模型。")
        caps = help_text(exe)
        if "--model" not in caps or "--effort" not in caps:
            raise LabError("无法确认 agy 能锁定模型和档位，已停止。")
        return [exe, "--model", model, "--effort", "medium"]
    if cli == "gemini":
        m = resolve(p, "gemini", "plan" if deep else "default")
        caps = help_text(m["bin"])
        if "--model" not in caps:
            raise LabError("无法锁定模型，已停止。")
        argv = [m["bin"], "--model", m["model"]]
        if m["effort"] and ("--effort" in caps or not caps):
            argv += ["--effort", m["effort"]]
        return argv
    m = resolve(p, "codex", "search" if deep else "default")
    argv = [m["bin"], "-m", m["model"]]
    if m["effort"]:
        argv += ["-c", 'model_reasoning_effort="%s"' % m["effort"]]
    return argv
