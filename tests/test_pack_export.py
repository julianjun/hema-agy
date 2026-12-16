"""The cell-imaging pack exporter publishes aggregate charts and tables without a manual allow-list and
keeps per-case images and per-sample tables on the server."""
import sys
import tempfile
import unittest
from pathlib import Path

PACK = Path(__file__).resolve().parents[1] / "packs/hematology-cell-fm/project"


class PackExportPolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(PACK))
        from portable import snapshot
        cls.snapshot = snapshot

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(PACK))

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()

    def test_new_project_can_publish_an_empty_board(self):
        from portable import preview
        from rh import workspace

        with tempfile.TemporaryDirectory() as root:
            project = Path(root).resolve() / "fresh"
            out = project.parent / "snapshot"
            workspace.init(project)
            self.snapshot.build(project, out, project.parent / "missing-data")
            counts = preview.index(out)
            preview.validate(out)
            self.assertTrue(counts)
            self.assertTrue(all(value == 0 for value in counts.values()), counts)
            self.assertFalse((out / "experiments").exists())
            self.assertFalse((out / "context/venue-audit").exists())
            self.assertEqual(self.snapshot.read_json(out / "context/datasets.json"), [])

    def write(self, name, text="", size=0):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode() if text else b"\0" * size)
        return path

    def test_aggregates_go_out_and_case_level_files_stay(self):
        ok = self.snapshot.aggregate
        self.assertIsNone(ok(self.write("gaps-DINOv2.png", size=1000)))
        self.assertIsNone(ok(self.write("scores.csv", "model,dataset,auroc\nA,B,0.8\n")))
        self.assertIn("病例图", ok(self.write("badcase-montage.png", size=1000)))
        self.assertIn("逐样本", ok(self.write("preds.csv", "image_path,label,score\nx.png,1,0.3\n")))
        self.assertIn("逐样本", ok(self.write("per_slide.tsv", "Slide_ID\tscore\nS1\t0.3\n")))
        self.assertIn("5000 行", ok(self.write("long.csv", "a,b\n" + "1,2\n" * 5001)))
        self.assertIn("MB", ok(self.write("big.png", size=6 << 20)))
        self.assertIn("不是汇总", ok(self.write("cell.jpg", size=10)))

    def test_plans_bring_the_notes_they_cite(self):
        self.write("scratch/plan/notes.md", "# 记录\n")
        self.write("scratch/plan/huge.json", size=300 << 10)
        body = "见 scratch/plan/notes.md 和 `scratch/plan/huge.json`，以及 scratch/../secret.md、scratch/missing.md"
        self.assertEqual(self.snapshot.mentioned(self.tmp, body), ["plan/notes.md"])

    def test_preparation_runs_share_only_identical_assets(self):
        publish = self.snapshot.publish_asset
        shared, out = {}, self.tmp / "snapshot"
        path = self.write("results/scores.csv", "a,b\n1,2\n")
        main = publish(out, "EXP-001", path, shared, infra=False)
        self.assertEqual(publish(out, "EXP-002", path, shared, infra=True), main)
        self.assertFalse((out / "experiments/EXP-002/scores.csv").exists())
        other = self.write("changed/scores.csv", "a,b\n1,3\n")
        self.assertNotEqual(publish(out, "EXP-003", other, shared, infra=True), main)
        self.assertNotEqual(publish(out, "EXP-004", path, shared, infra=False), main)
        self.assertEqual((out / main).read_bytes(), path.read_bytes())

    def test_compact_methods_keep_nulls_differences_and_unmatched_rows(self):
        from portable import corpus
        cols = ["paper_id", "original_title", "abstract", "paper_url", "authors"]
        with corpus.Atlas(self.tmp / "source.db") as atlas:
            db = atlas.db
            db.execute("INSERT INTO papers (id,key,title,abstract,url,authors) VALUES (1,'x','T','A','url','B')")
            for row in ([1, "T", "A", "url", "B"], [1, "T", None, "other", ""], [2, "T", "A", None, "C"]):
                packed = corpus.method_row(db, cols, row)
                if row[0] == 1:
                    self.assertNotIn("original_title", packed)
                self.assertEqual(corpus.method_row(db, cols, packed, restore=True), row)

    def test_retained_questions_survive_without_plans_or_result_links(self):
        s = self.snapshot
        task = {"id": "T001", "title": "研究问题", "status": "review", "_withdrawn": True,
                "dispatch": {"is_dispatch": True, "prompt": "最初的委托", "selected": ["旧操作"]}}
        branch = {"key": "size", "question": "大小有影响吗？", "scope": "now",
                  "contrast": "旧对照", "runs": [{"title": "旧操作"}]}
        s.write_json(self.tmp / "research/requests.json", {
            "T001": {"outline": {"goal": "识别变化", "branches": [branch]}, "links": {"EXP-001": ["size"]}}
        })
        out = self.tmp / "snapshot"
        s.write_records(self.tmp, out, [task])
        requests = s.read_json(out / "research/requests.json")
        self.assertEqual(set(requests["T001"]), {"outline"})
        spec = s.outline._check(requests["T001"]["outline"])
        self.assertEqual(spec["goal"], "识别变化")
        self.assertEqual(spec["branches"][0]["question"], branch["question"])
        self.assertEqual(spec["branches"][0]["scope"], "open")
        self.assertNotIn("runs", spec["branches"][0])
        self.assertNotIn("旧对照", str(requests))
        self.assertNotIn("旧操作", (out / "research/tasks/T001.md").read_text())


if __name__ == "__main__":
    unittest.main()
