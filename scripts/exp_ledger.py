#!/usr/bin/env python3
"""Experiment ledger entry point. Usage: python3 scripts/exp_ledger.py <new|run|start|close|list|show|compare|...> ...
Same as `rh exp ...`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from rh.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(["exp"] + sys.argv[1:]))
