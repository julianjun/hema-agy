#!/usr/bin/env python3
"""Environment self-check. Usage: python3 scripts/doctor.py [--live] [--net] [--json]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

from rh.doctor import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
