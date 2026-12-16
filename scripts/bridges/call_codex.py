#!/usr/bin/env python3
"""Call the `codex` CLI through a logical tier with a recorded handoff.

Example:
  python3 scripts/bridges/call_codex.py --tier codex_critic --prompt "..." --files research/shared.md
Equivalent to: rh call codex ...   (see rh/bridges/__init__.py)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from rh.bridges import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(cli="codex"))
