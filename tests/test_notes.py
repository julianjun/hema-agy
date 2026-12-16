"""Human notes: append-only journal, crash tolerance, direction history, timeline."""
from __future__ import annotations

import io
import json
from contextlib import redirect_stdout

from tests._util import ProjectCase

from rh import cli, gates, ledger, notes, records, status, timeline
from rh.util import read_doc, write_doc


class NotesTest(ProjectCase):
    def test_add_edit_done_delete_are_events(self):
        n = notes.add(self.project, "小病灶的 Dice 方差特别大，先看是不是标注噪声", "question", ["EXP-001"])
        self.assertEqual(n["id"], "N0001")
        notes.change(self.project, "N0001", "edit", text="改：先看标注一致性")
        t = notes.add(self.project, "跑 3 个 seed", "下一步")
        notes.change(self.project, t["id"], "done", text="已跑完")
        notes.change(self.project, "N0001", "delete")
        lines = notes.journal_path(self.project).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 5)  # nothing rewritten in place
        live = notes.list_notes(self.project)
        self.assertEqual([x["id"] for x in live], [t["id"]])
        self.assertEqual(live[0]["status"], "done")
        every = {x["id"]: x for x in notes.list_notes(self.project, include_deleted=True)}
        self.assertEqual(every["N0001"]["history"][0]["old"], "小病灶的 Dice 方差特别大，先看是不是标注噪声")
        md = notes.md_path(self.project).read_text(encoding="utf-8")
        self.assertIn(t["id"], md)
        self.assertNotIn("标注一致性", md)

    def test_torn_last_line_is_skipped(self):
        notes.add(self.project, "第一条", "insight")
        with open(notes.journal_path(self.project), "a", encoding="utf-8") as fh:
            fh.write('{"op": "add", "id": "N0002", "te')  # crash mid-write
        self.assertEqual(len(notes.list_notes(self.project)), 1)
        n = notes.add(self.project, "崩溃后继续写", "note")
        self.assertEqual(n["id"], "N0002")
        self.assertEqual(len(notes.list_notes(self.project)), 2)

    def test_rejects_bad_input(self):
        from rh.util import RHError

        with self.assertRaises(RHError):
            notes.add(self.project, "   ")
        with self.assertRaises(RHError):
            notes.add(self.project, "x", "nonsense-type")
        with self.assertRaises(RHError):
            notes.change(self.project, "N0404", "done")

    def test_direction_history_updates_project(self):
        notes.add(self.project, "导师让调研 CT 低剂量去噪", "direction", why="导师要求")
        notes.add(self.project, "收敛到：层间不连续噪声的自监督去噪", "direction", ["OBS-001"], why="复现发现泊松假设不成立")
        meta, _ = read_doc(self.project / "research" / "project.md")
        self.assertEqual(meta["current_direction"], "收敛到：层间不连续噪声的自监督去噪")
        d = (self.project / "research" / "DIRECTION.md").read_text(encoding="utf-8")
        self.assertLess(d.index("N0002"), d.index("N0001"))  # newest first
        self.assertIn("泊松假设不成立", d)

    def test_status_and_timeline_surface_notes(self):
        notes.add(self.project, "别碰评测脚本", "note")
        pin = notes.add(self.project, "先复现 nnU-Net 再谈 idea", "todo")
        notes.change(self.project, pin["id"], "pin")
        st = status.compute(self.project)
        self.assertEqual(st["notes"]["pinned"][0]["id"], pin["id"])
        self.assertIn("先复现 nnU-Net", status.render(st))
        e = ledger.new(self.project, "种子方差", "probe", "看 3 个 seed 的方差是否大于改进幅度", command="true")
        ledger.run(self.project, e["id"])
        ledger.close(self.project, e["id"], "supports", "方差 0.8 大于改进 0.4，必须报多 seed", "改报 mean±std")
        notes.add(self.project, "这个结论要写进论文的实验设置", "insight", [e["id"]])
        evs = timeline.events(self.project)
        kinds = {x["kind"] for x in evs}
        self.assertTrue({"note", "exp"} <= kinds)
        story = timeline.exp_story(self.project, e["id"])
        self.assertEqual(story["verdict"], "supports")
        self.assertEqual(story["next"], "改报 mean±std")
        self.assertEqual(len(story["notes"]), 1)
        self.assertIn("复盘", timeline.render(evs))

    def test_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli.main(["note", "add", "试试把损失改成 log 聚合", "--type", "想法", "--about", "I001"]), 0)
            self.assertEqual(cli.main(["note", "list", "--json"]), 0)
            self.assertEqual(cli.main(["direction", "set", "从分割转向不确定性", "--why", "Baseline 已饱和"]), 0)
            self.assertEqual(cli.main(["timeline", "--limit", "5"]), 0)
        self.assertIn("N0001", buf.getvalue())
        self.assertEqual(cli.main(["note", "done", "N0404"]), 2)


class CharterExploringTest(ProjectCase):
    def test_exploring_mode_passes_with_rough_direction(self):
        pm = self.project / "research" / "project.md"
        self.assertFalse(gates.gate_charter(self.project).passed)
        meta, body = read_doc(pm)
        meta.update({"rough_idea": "医学分割里小目标总是漏，可能是下采样的锅", "compute": "2×4090"})
        write_doc(pm, meta, body)
        r = gates.gate_charter(self.project)
        self.assertTrue(r.passed, r.items)
        self.assertTrue(any("探索期" in i["msg"] and i["level"] == "WARN" for i in r.items))
        meta["stage_mode"] = "focused"
        write_doc(pm, meta, body)
        self.assertFalse(gates.gate_charter(self.project).passed)  # focused needs task + RQ + type
