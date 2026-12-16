"""Temporary projects for tests: never touch the real research/ folder."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from lab.core import P, TOOL_ROOT, atomic_write, write_json
from lab.cli import scaffold

PLAN = """---
round: R001
version: 1
author: gemini
---
# R001 · 小目标到底差在哪

## 这一轮想弄清什么
先确认“小目标差”是不是真的。

## E1 · 按目标大小分组看结果
- **想弄清**：小目标是不是明显更差
- **数据**：数据集A（分割：官方 train 训练，官方 test 测试）
- **怎么做**：默认配置训练一次，按面积三等分算 Dice。【改动】只训练 1 折。
- **参照**：nnU-Net 默认流程（Isensee 2021）
- **谁和谁比**：小 / 中 / 大三组
- **正常应该看到**：小目标低 5–10 个点
- **看到什么算意外**：小目标不差，或差距集中在某一类
- **要看的细节**：每组最差 16 个样本
- **代价**：约 3 GPU·小时，1 个种子
- **局限**：没有病人编号，按官方划分

## E2 · 看看标注
- **想弄清**：小目标标注是不是不全
- **数据**：数据集A
- **怎么做**：随机抽 50 张小目标图看标注
- **参照**：Metrics Reloaded 的质控建议
- **谁和谁比**：无对照，人工清点
- **正常应该看到**：九成以上标注完整
- **看到什么算意外**：大量小目标漏标
- **代价**：20 分钟

## 本轮合计
约 3.5 小时
"""


class ProjectCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.mkdtemp(prefix="labtest-")
        self.root = Path(self._tmp)
        for name in (".agents", "guides"):
            shutil.copytree(str(TOOL_ROOT / name), str(self.root / name))
        shutil.copy2(str(TOOL_ROOT / ".gitignore"), str(self.root / ".gitignore"))
        write_json(self.root / "lab.json", {})
        scaffold(self.root)
        subprocess.run(["git", "init", "-q"], cwd=str(self.root), check=True)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(self.root), check=True)
        subprocess.run(["git", "config", "user.name", "t"], cwd=str(self.root), check=True)
        self.p = P(self.root)
        # Unit tests simulate both roles in a temporary project, regardless of the test runner.
        ancestor = patch("lab.core._agent_ancestor", return_value="")
        ancestor.start()
        self.addCleanup(ancestor.stop)
        self._env = dict(os.environ)
        os.environ["LAB_ROOT"] = str(self.root)
        for k in list(os.environ):
            if k.startswith(("LAB_AGENT", "CODEX_", "AGY_", "ANTIGRAVITY_", "LAB_GEMINI", "LAB_CODEX")):
                os.environ.pop(k)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._env)
        shutil.rmtree(self._tmp, ignore_errors=True)

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        atomic_write(path, text)
        return path
