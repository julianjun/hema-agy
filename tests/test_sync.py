import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab import sync
from lab.core import write_json
from tests._util import ProjectCase


def git(root, *args):
    return subprocess.run(["git", *args], cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True).stdout


class SyncTest(ProjectCase):
    def test_only_text_record_is_pushed(self):
        root = self.root
        self.write("research/rounds/R001/plan.md", "# 方案\n")
        self.write("research/rounds/R001/charts/curve.png", "png")         # charts are allowed
        self.write("research/rounds/R001/worst16.png", "png")              # sample images are not
        self.write("exp/R001/train.py", "print(1)\n")
        self.write("exp/R001/model.pt", "weights")
        self.write("configs/a.nii.gz", "x")
        self.write("notes/.env", "KEY=1")
        self.write("exp/R001/leak.py", "token = 'sk-" + "a" * 30 + "'\n")
        self.write("runs/R001/E1/x/log.txt", "ignored by .gitignore")
        self.write("data/raw/img.png", "ignored by .gitignore")
        bare = Path(tempfile.mkdtemp(prefix="bare-"))
        self.addCleanup(shutil.rmtree, str(bare), True)
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        git(root, "remote", "add", "origin", str(bare))

        cap = sync.capacity(self.p)
        blocked = {f for f, _ in cap["blocked"]}
        # weights, NIfTI and .env never even reach the list (.gitignore); the rest is blocked here
        self.assertEqual(blocked, {"research/rounds/R001/worst16.png", "exp/R001/leak.py"})
        res = sync.sync(self.p, "R001 测试")
        self.assertTrue(res["committed"], res)
        self.assertTrue(res["pushed"], res)
        files = set(git(root, "ls-files").split())
        self.assertIn("research/rounds/R001/plan.md", files)
        self.assertIn("research/rounds/R001/charts/curve.png", files)
        self.assertIn("research/INDEX.md", files)
        self.assertTrue(files.isdisjoint(blocked | {"exp/R001/model.pt", "configs/a.nii.gz", "notes/.env"}))
        self.assertFalse(any(f.startswith(("runs/", "data/")) for f in files))
        self.assertIn("R001 测试", git(bare, "log", "--oneline", "--all"))

        again = sync.sync(self.p, "无变化", push=False)
        self.assertFalse(again["committed"])

    def test_refuses_over_limit(self):
        write_json(self.p.config, {"sync": {"max_files": 3}})
        for i in range(5):
            self.write("research/n%d.md" % i, "x")
        res = sync.sync(self.p, "太多")
        self.assertFalse(res["committed"])
        self.assertIn("上限", res["message"])

    def test_no_remote_is_reported(self):
        res = sync.sync(self.p, "本地")
        self.assertTrue(res["committed"])
        self.assertFalse(res["pushed"])
        self.assertIn("没有配置远程仓库", res["message"])


if __name__ == "__main__":
    unittest.main()
