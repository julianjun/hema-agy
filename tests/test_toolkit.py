"""The toolkit (lenses, pitfalls, fixes, protocols …) and the offline paper index stay well-formed."""
import unittest

from lab import papers
from lab.core import TOOL_ROOT, read_md

KINDS = {"lens", "pattern", "fix", "tool", "pitfall", "protocol"}
STATUSES = {"seed", "verified", "needs_check"}


class ToolkitTest(unittest.TestCase):
    def test_entries(self):
        entries = [f for f in (TOOL_ROOT / "toolkit").glob("*.md") if f.name not in ("INDEX.md", "VERIFY_TODO.md")]
        self.assertGreater(len(entries), 200)
        ids = set()
        for f in entries:
            meta, body = read_md(f)
            self.assertEqual(meta.get("id"), f.stem, f.name)
            self.assertIn(meta.get("kind"), KINDS, f.name)
            self.assertIn(meta.get("status"), STATUSES, f.name)
            self.assertTrue(meta.get("title"), f.name)
            if meta.get("status") == "verified":
                self.assertTrue(meta.get("checked"), "%s is verified but has no `checked:` line" % f.name)
            self.assertIn("## 最小做法", body, f.name)
            ids.add(f.stem)
        index = (TOOL_ROOT / "toolkit" / "INDEX.md").read_text(encoding="utf-8")
        missing = [i for i in ids if i not in index]
        self.assertEqual(missing, [], "INDEX.md is stale")


class PapersTest(unittest.TestCase):
    def test_offline_search(self):
        st = papers.stats(root=TOOL_ROOT)
        self.assertGreater(st["papers"], 100_000)
        hits = papers.search("dataset bias", top=50, venue="ICLR", year_from=2025, root=TOOL_ROOT)
        self.assertTrue(any("Dataset Bias" in h["title"] for h in hits), [h["title"] for h in hits[:5]])
        for h in hits:
            self.assertEqual(h["venue"], "ICLR")
            self.assertGreaterEqual(int(h["year"]), 2025)


if __name__ == "__main__":
    unittest.main()
