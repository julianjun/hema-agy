import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from lab.core import TOOL_ROOT

try:
    from PIL import Image, ImageDraw
except ImportError:  # Pillow is optional for the tool itself
    Image = None


@unittest.skipIf(Image is None, "needs Pillow")
class DedupTest(unittest.TestCase):
    def test_cross_split_duplicates_are_listed_first(self):
        root = Path(tempfile.mkdtemp(prefix="dedup-"))
        self.addCleanup(shutil.rmtree, str(root), True)
        for split in ("train", "test"):
            (root / "data" / split).mkdir(parents=True)

        def draw(path, shift=0, colour=(200, 60, 60)):
            im = Image.new("RGB", (64, 64), (20, 20, 20))
            ImageDraw.Draw(im).rectangle((10 + shift, 10, 40 + shift, 50), fill=colour)
            im.save(path)
        draw(root / "data/train/a.png")
        draw(root / "data/test/a_copy.png")                     # exact duplicate across splits
        draw(root / "data/train/b.png", colour=(60, 200, 60))
        draw(root / "data/train/b_jpeg.jpg", colour=(60, 200, 60))  # re-encoded: near duplicate
        draw(root / "data/test/c.png", shift=18, colour=(60, 60, 200))
        out = root / "out"
        r = subprocess.run([sys.executable, str(TOOL_ROOT / "tools" / "dedup.py"), str(root / "data"), "--out", str(out)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(out / "exact.csv", encoding="utf-8") as fh:
            exact = list(csv.DictReader(fh))
        first = [row for row in exact if row["group"] == "0"]
        self.assertEqual({row["split"] for row in first}, {"train", "test"})
        self.assertEqual(first[0]["cross_split"], "1")
        with open(out / "near.csv", encoding="utf-8") as fh:
            near = list(csv.DictReader(fh))
        self.assertTrue(any("b_jpeg" in row["file_a"] + row["file_b"] for row in near), near)
        self.assertTrue((out / "summary.txt").is_file())
        self.assertTrue((root / "data/test/a_copy.png").is_file())  # read-only: nothing deleted


if __name__ == "__main__":
    unittest.main()
