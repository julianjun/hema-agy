"""Shared helpers: temporary projects and mock CLIs."""
from __future__ import annotations

import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
MOCKS = Path(__file__).resolve().parent / "mocks"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
MOCK_CODEX_MODEL_OVERRIDES = {
    "RH_TIER_CODEX_CRITIC_MODEL": "mock-astra",
    "RH_TIER_CODEX_CODER_MODEL": "mock-sol",
}
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rh import workspace  # noqa: E402


class ProjectCase(unittest.TestCase):
    """Each test gets a fresh initialised project and an isolated environment."""

    init_project = True

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rh-test-"))
        self.project = self.tmp / "proj"
        self.project.mkdir()
        self.bindir = self.tmp / "bin"
        self.bindir.mkdir()
        self.env = mock.patch.dict(os.environ, {"RH_PROJECT": str(self.project), "RH_AGENT": "test",
                                                "RH_AGY_AGENTS_DIR": str(self.tmp / "agy-agents"),
                                                "RH_PLAYBOOK_HOME": str(self.tmp / "playbook"),
                                                "RH_CARDS_HOME": str(self.tmp / "cards"),
                                                "MOCK_LOG": str(self.tmp / "mock.log")})
        self.env.start()
        for k in [k for k in os.environ if k.startswith("RH_TIER_") or k.startswith("MOCK_") and k != "MOCK_LOG"]:
            del os.environ[k]
        os.environ.pop("RH_ALLOW_AGENT_APPROVAL", None)
        if self.init_project:
            workspace.init(self.project, title="测试课题")

    def tearDown(self) -> None:
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install_mock(self, name: str, help_mode: str = "full") -> Path:
        src = (MOCKS / ("mock_%s.py" % name)).read_text(encoding="utf-8")
        src = src.replace('HELP_MODE = "full"', 'HELP_MODE = "%s"' % help_mode)
        src = src.replace("#!/usr/bin/env python3", "#!%s" % sys.executable, 1)
        dst = self.bindir / name
        dst.write_text(src, encoding="utf-8")
        dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        os.environ["RH_%s_BIN" % name.upper()] = str(dst)
        if name == "codex":
            os.environ.update(MOCK_CODEX_MODEL_OVERRIDES)
        return dst

    def mock_calls(self):
        import json

        p = Path(os.environ["MOCK_LOG"])
        if not p.is_file():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    def approve(self, task_id: str) -> None:
        """Simulate a human approval at a terminal."""
        from rh import cli

        with mock.patch("rh.records.require_human") as terminal:
            self.assertEqual(cli.main(["task", "approve", task_id]), 0)
            terminal.assert_called_once()
