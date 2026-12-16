"""Test package. Isolate caches and project discovery before any `rh` import."""
import os
import tempfile

os.environ["RH_CACHE_DIR"] = tempfile.mkdtemp(prefix="rh-test-cache-")
os.environ.setdefault("RH_CARDS_HOME", tempfile.mkdtemp(prefix="rh-test-cards-"))
for _k in list(os.environ):
    if _k.startswith("RH_TIER_") or _k in ("RH_PROJECT", "RH_AGY_BIN", "RH_CODEX_BIN", "RH_ALLOW_AGENT_APPROVAL",
                                          "RH_AGENT", "RH_MODELS_CONFIG"):
        del os.environ[_k]
