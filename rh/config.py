"""Model tier configuration: config/models.yaml + project override + env."""
from __future__ import annotations

import copy
import fnmatch
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import yamlish
from .util import RH_HOME, RHError, find_project

TIERS = ("agy_brain", "agy_coder", "agy_worker", "codex_critic", "codex_coder")
CACHE_DIR = Path(os.environ.get("RH_CACHE_DIR", str(Path.home() / ".cache" / "research-harness")))


def resolve_cli_bin(binary: str) -> Optional[str]:
    """Locate a CLI binary on PATH, falling back to standard user-local install dirs."""
    if not binary:
        return None
    found = shutil.which(binary)
    if found:
        return found
    if os.path.sep in binary:
        p = Path(binary).expanduser()
        return str(p) if (p.is_file() and os.access(str(p), os.X_OK)) else None
    home = Path.home()
    for cand in (home / ".local" / "bin" / binary, home / ".local" / "node" / "bin" / binary):
        if cand.is_file() and os.access(str(cand), os.X_OK):
            return str(cand)
    return None


def _deep_merge(base: Dict[str, Any], over: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def config_path() -> Path:
    return Path(os.environ.get("RH_MODELS_CONFIG", str(RH_HOME / "config" / "models.yaml")))


def load_models_config(project: Optional[Path] = None) -> Dict[str, Any]:
    path = config_path()
    try:
        cfg = yamlish.load(path.read_text(encoding="utf-8")) or {}
    except OSError as exc:
        raise RHError("cannot read models config %s: %s" % (path, exc))
    proj = project if project is not None else find_project(required=False)
    if proj:
        over_path = Path(proj) / ".research" / "models.yaml"
        if over_path.is_file():
            cfg = _deep_merge(cfg, yamlish.load(over_path.read_text(encoding="utf-8")) or {})
    for name in ("agy", "codex"):
        env_bin = os.environ.get("RH_%s_BIN" % name.upper())
        if env_bin:
            cfg.setdefault("clis", {}).setdefault(name, {})["bin"] = env_bin
    for tier, tcfg in (cfg.get("tiers") or {}).items():
        env_model = os.environ.get("RH_TIER_%s_MODEL" % tier.upper())
        env_effort = os.environ.get("RH_TIER_%s_EFFORT" % tier.upper())
        if env_model:
            tcfg["model"] = env_model
            tcfg["_model_source"] = "env"
        if env_effort:
            tcfg["effort"] = env_effort
    validate_config(cfg)
    return cfg


def validate_config(cfg: Dict[str, Any]) -> None:
    tiers = cfg.get("tiers") or {}
    clis = cfg.get("clis") or {}
    for t in TIERS:
        if t not in tiers:
            raise RHError("models.yaml: missing tier %r" % t)
        tc = tiers[t]
        cli = tc.get("cli")
        if cli not in clis:
            raise RHError("models.yaml: tier %s uses unknown cli %r" % (t, cli))
        efforts = clis[cli].get("efforts") or []
        if efforts and tc.get("effort") not in efforts:
            raise RHError(
                "models.yaml: tier %s effort %r not in %s for %s (no silent downgrade)"
                % (t, tc.get("effort"), efforts, cli)
            )
        if tc.get("access") not in ("read-only", "workspace-write"):
            raise RHError("models.yaml: tier %s access must be read-only or workspace-write" % t)
        if not tc.get("model"):
            raise RHError("models.yaml: tier %s has no model" % t)


# ─── model resolution ──────────────────────────────────────────────────────

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]*[A-Za-z0-9]")


def parse_model_list(text: str) -> List[str]:
    """Parse `agy models` output (JSON or human-readable lines) into IDs."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        data = json.loads(text)
        items = data.get("models", data) if isinstance(data, dict) else data
        out = []
        for it in items if isinstance(items, list) else []:
            if isinstance(it, str):
                out.append(it)
            elif isinstance(it, dict):
                v = it.get("id") or it.get("slug") or it.get("name")
                if v:
                    out.append(str(v))
        return out
    except ValueError:
        pass
    out = []
    for line in text.splitlines():
        line = line.strip().lstrip("*->•").strip()
        if not line or line.endswith(":") or line.lower().startswith(("available", "models", "id ", "name ")):
            continue
        m = _ID.search(line)
        if m and "-" in m.group(0) and any(c.isalpha() for c in m.group(0)):
            out.append(m.group(0))
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            uniq.append(x)
    return uniq


def _version_key(model_id: str):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", model_id)]


def resolve_model(prefer: List[str], available: Optional[List[str]]) -> Dict[str, Any]:
    """Pick a model: first pattern with matches wins; among matches the newest version."""
    if available:
        for pat in prefer:
            hits = [m for m in available if fnmatch.fnmatch(m, pat)]
            if hits:
                hits.sort(key=_version_key, reverse=True)
                return {"model": hits[0], "resolved_by": "listing", "pattern": pat}
    for pat in prefer:
        if not any(ch in pat for ch in "*?["):
            return {"model": pat, "resolved_by": "fallback-unlisted", "pattern": pat}
    return {"model": None, "resolved_by": "unresolved", "pattern": None}


def list_codex_models() -> Optional[List[str]]:
    """Discover locally available Codex model slugs from $CODEX_HOME/{config.toml,models_cache.json}."""
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))).expanduser()
    if not codex_home.exists():
        return None
    visible: List[str] = []
    hidden: List[str] = []
    cfg_toml = codex_home / "config.toml"
    if cfg_toml.is_file():
        try:
            text = cfg_toml.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'^\s*model\s*=\s*"([A-Za-z0-9._:/-]+)"', text, re.M):
                visible.append(m.group(1))
            nux = re.search(r"\[tui\.model_availability_nux\](.*?)(?:\n\[|\Z)", text, re.S)
            if nux:
                for m in re.finditer(r'^\s*"?([A-Za-z0-9._-]+)"?\s*=\s*\d+', nux.group(1), re.M):
                    visible.append(m.group(1))
        except OSError:
            pass
    mcache = codex_home / "models_cache.json"
    if mcache.is_file():
        try:
            data = json.loads(mcache.read_text(encoding="utf-8", errors="replace"))
            for item in (data.get("models") or []) if isinstance(data, dict) else []:
                if not isinstance(item, dict) or not item.get("slug"):
                    continue
                slug = str(item["slug"])
                if item.get("visibility") == "hide" or item.get("upgrade"):
                    hidden.append(slug)
                else:
                    visible.append(slug)
        except (OSError, ValueError):
            pass
    out: List[str] = []
    seen = set()
    for slug in visible + hidden:
        if slug not in seen:
            seen.add(slug)
            out.append(slug)
    return out or None


def list_cli_models(cfg: Dict[str, Any], cli: str, use_cache: bool = True, timeout: int = 30) -> Optional[List[str]]:
    if cli == "codex":
        return list_codex_models()
    ccfg = (cfg.get("clis") or {}).get(cli) or {}
    args = ccfg.get("list_models_args")
    if not args:
        return None
    raw_bin = ccfg.get("bin", cli)
    exe = resolve_cli_bin(raw_bin) or raw_bin
    cache = CACHE_DIR / ("%s_models.json" % cli)
    if use_cache and cache.is_file() and time.time() - cache.stat().st_mtime < 6 * 3600:
        try:
            data = json.loads(cache.read_text())
            if data.get("bin") == exe:
                return data.get("models") or None
        except (OSError, ValueError):
            pass
    proc = None
    for attempt in range(2):
        try:
            proc = subprocess.run(
                [exe] + list(args),
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=timeout, text=True,
            )
        except (OSError, subprocess.TimeoutExpired):
            proc = None
        if proc is not None and proc.returncode == 0:
            break
        if attempt == 0:
            time.sleep(1.0)
    if proc is None or proc.returncode != 0:
        return None
    models = parse_model_list(proc.stdout)
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"bin": exe, "models": models}))
    except OSError:
        pass
    return models or None


def tier_settings(cfg: Dict[str, Any], tier: str, model_override: Optional[str] = None,
                  effort_override: Optional[str] = None, use_cache: bool = True) -> Dict[str, Any]:
    if tier not in (cfg.get("tiers") or {}):
        raise RHError("unknown tier %r (choose from %s)" % (tier, ", ".join(TIERS)))
    tc = dict(cfg["tiers"][tier])
    cli = tc["cli"]
    ccfg = dict(cfg["clis"][cli])
    raw_bin = ccfg.get("bin", cli)
    resolved_bin = resolve_cli_bin(raw_bin) or raw_bin
    available: Optional[List[str]] = None
    res: Dict[str, Any]
    if model_override:
        res = {"model": model_override, "resolved_by": "cli-flag", "pattern": None}
    elif tc.get("model") and tc.get("model") != "auto":
        res = {"model": tc["model"], "resolved_by": tc.get("_model_source", "config"), "pattern": None}
    else:
        available = list_cli_models(cfg, cli, use_cache=use_cache)
        res = resolve_model(list(tc.get("prefer") or []), available)
    effort = effort_override or tc.get("effort")
    efforts = ccfg.get("efforts") or []
    if efforts and effort not in efforts:
        raise RHError("effort %r not supported for %s (allowed: %s)" % (effort, cli, ", ".join(efforts)))
    if not res.get("model"):
        if cli == "codex":
            raise RHError("tier %s: no matching model in the local Codex model catalog. "
                          "Refresh the catalog or set RH_TIER_%s_MODEL." % (tier, tier.upper()))
        raise RHError("tier %s: could not resolve a model; set RH_TIER_%s_MODEL" % (tier, tier.upper()))
    fallback_model = None
    fallback_effort = tc.get("fallback_effort") or effort
    if tc.get("fallback_prefer") and not model_override and tc.get("_model_source") != "env":
        if available is None:
            available = list_cli_models(cfg, cli, use_cache=use_cache)
        fb = resolve_model(list(tc.get("fallback_prefer") or []), available)
        if fb.get("model") and fb["model"] != res["model"]:
            fallback_model = fb["model"]
    return {
        "tier": tier,
        "cli": cli,
        "bin": resolved_bin,
        "model": res["model"],
        "model_resolved_by": res["resolved_by"],
        "effort": effort,
        "fallback_model": fallback_model,
        "fallback_effort": fallback_effort,
        "access": tc.get("access", "read-only"),
        "write_forbidden": bool(tc.get("write_forbidden")),
        "persona": tc.get("persona", ""),
        "role": tc.get("role", ""),
        "timeout_sec": float(ccfg.get("timeout_sec", 3600)),
        "cli_cfg": ccfg,
    }
