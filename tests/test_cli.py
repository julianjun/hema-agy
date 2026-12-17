import contextlib
import io
import json
import os
import sys
import tempfile
import shutil
import unittest
from pathlib import Path

from lab import rounds, runs
from lab.cli import main, parse_run
from lab.core import LabError
from tests._util import PLAN, ProjectCase


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ParseRunTest(unittest.TestCase):
    def test_options_before_command_only(self):
        a = parse_run(["R1", "E1", "--data", "A,B", "--name", "x", "--", "python", "t.py", "--data", "z"])
        self.assertEqual((a.round, a.exp, a.data, a.name), ("R1", "E1", "A,B", "x"))
        self.assertEqual(a.cmd_argv, ["python", "t.py", "--data", "z"])
        a = parse_run(["R1", "E1", "python", "train.py", "--lr", "0.1"])
        self.assertIsNone(a.data)
        self.assertEqual(a.cmd_argv, ["python", "train.py", "--lr", "0.1"])
        a = parse_run(["R1", "E1", "--data=A", "--detach", "bash", "x.sh"])
        self.assertTrue(a.detach)
        self.assertEqual(a.data, "A")
        with self.assertRaises(LabError):
            parse_run(["R1"])


class CliTest(ProjectCase):
    def test_resources_and_gpu(self):
        self.assertEqual(run_cli("resources")[0], 0)
        rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        rounds.decide(self.p, "R001", {"E1": ("approved", "")}, via="test")
        os.environ["CUDA_VISIBLE_DEVICES"] = "3"
        cmd = [sys.executable, "-c", "import os; print(os.environ['CUDA_VISIBLE_DEVICES'])"]
        self.assertEqual(run_cli("run", "R001", "E1", "--gpu", "0,1", "--", *cmd)[0], 0)
        row = runs.list_runs(self.p)[0]
        self.assertEqual(row["cuda"], "0,1")
        self.assertEqual((self.root / row["dir"] / "log.txt").read_text().strip(), "0,1")
        self.assertIn("[GPU 0,1]", run_cli("runs")[1])
        self.assertEqual(os.environ["CUDA_VISIBLE_DEVICES"], "3")
        for gpu, expected in (("", "3"), ("2", "2")):
            res = runs.start(self.p, "R001", "E1", cmd, name="test"+expected, gpu=gpu, detach=True)
            res["supervisor"].wait(timeout=10)
            self.assertEqual((res["dir"] / "log.txt").read_text().strip(), expected)
            self.assertEqual(json.loads((res["dir"] / "meta.json").read_text())["cuda"], expected)

    def test_status_new_show(self):
        code, out, _ = run_cli()
        self.assertEqual(code, 0)
        self.assertIn("lab new", out)  # no rounds yet: tells you how to start
        code, out, _ = run_cli("new", "我想看看小目标是不是特别差")
        self.assertEqual(code, 0, out)
        self.assertIn("R001", out)
        self.write("research/rounds/R001/plan.md", PLAN)
        code, out, _ = run_cli()
        self.assertIn("Codex", out)
        self.assertIn("lab-review", out)
        code, out, _ = run_cli("show", "R1")
        self.assertEqual(code, 0)
        self.assertIn("按目标大小分组看结果", out)
        code, out, _ = run_cli("check", "R1")
        self.assertEqual(code, 0, out)

    def test_run_through_cli(self):
        rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        rounds.decide(self.p, "R001", {"E1": ("approved", "")}, via="test")
        code, out, err = run_cli("run", "R1", "E1", "--data", "数据集A", "--name", "smoke", "--",
                                 sys.executable, "-c", "import sys; print('hi', sys.argv[1:])", "--data", "z")
        self.assertEqual(code, 0, err)
        rows = runs.list_runs(self.p, "R001")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["data"], ["数据集A"])
        log = (self.root / "runs" / "R001" / "E1" / rows[0]["run"] / "log.txt").read_text()
        self.assertIn("['--data', 'z']", log)
        code, out, err = run_cli("run", "R1", "E2", "--", sys.executable, "-c", "pass")
        self.assertEqual(code, 2)
        self.assertIn("没批准", err)

    def test_detached_run_records_exit_code(self):
        rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        rounds.decide(self.p, "R001", {"E1": ("approved", "")}, via="test")
        res = runs.start(self.p, "R001", "E1", [sys.executable, "-c", "import sys; print('bye'); sys.exit(3)"],
                         data="数据集A", detach=True)
        res["supervisor"].wait(timeout=10)
        meta = json.loads((res["dir"] / "meta.json").read_text())
        self.assertEqual(meta.get("status"), "failed")
        self.assertEqual(meta.get("exit_code"), 3)
        self.assertIn("bye", (res["dir"] / "log.txt").read_text())

    def test_human_only_commands_refuse_assistants(self):
        rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/directions.md", "# 方向\n\n## D1 · 甲\n")
        rounds.new_round(self.p, "再试")
        self.write("research/rounds/R002/plan.md", PLAN)
        os.environ["LAB_AGENT"] = "codex"
        for argv in (["approve", "R2", "E1", "-y"], ["pick", "R1", "D1"], ["trash", "R1", "--why", "x"],
                     ["data", "verdict", "数据集A", "分割", "ok", "-y"]):
            code, _, err = run_cli(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("只能由研究员本人做", err, argv)

    def test_init_new_project(self):
        dest = Path(tempfile.mkdtemp(prefix="labinit-")) / "proj"
        self.addCleanup(shutil.rmtree, str(dest.parent), True)
        code, out, err = run_cli("init", str(dest))
        self.assertEqual(code, 0, err)
        for rel in ("bin/lab", "lab/cli.py", "tools/dedup.py", "AGENTS.md", "GEMINI.md", "research/BRIEF.md",
                    ".agents/skills/lab-plan/SKILL.md", "research/datasets"):
            self.assertTrue((dest / rel).exists(), rel)
        self.assertTrue(os.access(str(dest / "bin" / "lab"), os.X_OK))


if __name__ == "__main__":
    unittest.main()
