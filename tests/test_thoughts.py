"""Curation uses temporary projects and the domain functions, never the human write API."""
import json

from rh import inquiry, ledger, notes, records, status, timeline, workspace
from rh.dashboard.server import Views
from rh.util import RHError
from tests._util import ProjectCase


class ThoughtTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.views = Views(self.project)
        n = notes.add(self.project, "要考虑时序吗", "question")["id"]
        self.fields = dict(sources=[n], expected="有帮助", observed="待测", explanation="时序",
                           rival="背景", test="打乱顺序", cost="5 分钟")
        self.q = records.create(self.project, "why", "能否打乱", self.fields)[0]
        self.h = records.create(self.project, "hyp", "远帧干扰", dict(motivated_by=[self.q]))[0]
        self.i = records.create(self.project, "idea", "衰减远帧", dict(grounded_by=[self.h]))[0]

    def test_delete_restore_does_not_change_evidence_or_reuse_ids(self):
        p = self.project
        ledger.new(p, "保留实验", "probe", "验证打乱时序是否改变预测", hypothesis=self.h)
        child = records.create(p, "why", "另一个方向", dict(self.fields, parent=self.q, sources=[self.q]))[0]
        records.update(p, self.i, log="保留这条历史")
        records.create(p, "task", "引用追问", {"related": [self.q]})
        before = {f: f.read_bytes() for folder in ("research", "experiments")
                  for f in (p / folder).rglob("*") if f.is_file()}
        selected = [self.q, self.h, self.i]
        records.curate(p, selected, "delete")
        self.assertEqual([child], [r["id"] for r in inquiry.threads(p)])
        self.assertEqual("deleted", inquiry.threads(p)[0]["evidence"][0]["kind"])
        self.assertEqual([child], [q["id"] for q in self.views.summary()["questions"]])
        self.assertEqual([], self.views.research()["idea"])
        self.assertEqual(0, self.views.summary()["counts"]["hyp"])
        self.assertEqual("deleted", status.trail(p, "EXP-001")["nodes"][1]["kind"])
        self.assertTrue(self.views.story("EXP-001")["hypothesis"]["deleted"])
        with self.assertRaisesRegex(RHError, "回收站"):
            inquiry.handoff(p, "codex", "核对历史", [self.i])
        self.assertFalse(set(selected) & {r["id"] for r in timeline.events(p)})
        self.assertFalse([m for m in workspace.check(p) if "不存在" in m["msg"]])
        self.assertEqual(set(selected), {r["id"] for r in Views(p).thoughts() if r["deleted_at"]})
        self.assertEqual("I002", records.create(p, "idea", "新方向")[0])
        records.curate(p, selected, "restore")
        self.assertEqual("远帧干扰", self.views.story("EXP-001")["hypothesis"]["statement"])
        self.assertEqual([child], inquiry.threads(p)[0]["children"])
        self.assertEqual([self.i], inquiry.threads(p)[0]["ideas"])
        self.assertEqual("EXP-001", inquiry.threads(p)[0]["hypotheses"][0]["experiments"][0]["id"])
        self.assertIn("保留这条历史", str(timeline.events(p)))
        self.assertEqual(before, {f: f.read_bytes() for f in before})

    def test_no_resurfacing_when_last_question_is_deleted(self):
        p = self.project
        o = records.create(p, "obs", "上游观察")[0]
        q = records.create(p, "why", "待追问", dict(self.fields, sources=[o]))[0]
        records.curate(p, [q, self.q], "delete")
        summary = self.views.summary(requested_advice=True)
        self.assertEqual([], summary["questions"])
        self.assertFalse({q, self.q, o} & {a["ref"] for a in summary["advice"]})
        self.assertNotIn("追问（", status.render(status.compute(p, refresh=False)))

    def test_proposer_is_independent_of_author_and_survives_restore(self):
        p = self.project
        self.assertFalse((p / ".research/thoughts.json").exists())
        self.assertEqual({"unknown"}, {r["proposed_by"] for r in self.views.thoughts()})
        self.assertFalse((p / ".research/thoughts.json").exists())
        records.curate(p, [self.i, "N0001"], "origin", "human")
        records.curate(p, [self.q], "origin", "ai")
        records.curate(p, [self.i], "delete")
        records.curate(p, [self.i], "restore")
        rows = {r["id"]: r for r in self.views.thoughts()}
        self.assertEqual("test", rows[self.i]["author"])
        self.assertEqual("human", rows[self.i]["proposed_by"])
        self.assertEqual("human", rows["N0001"]["proposed_by"])
        self.assertEqual("ai", inquiry.threads(p)[0]["proposed_by"])
        self.assertNotIn("proposed_by", records.load(p, self.i)[0])

    def test_notes_in_organizer_have_a_limited_scope(self):
        p = self.project
        direction = notes.add(p, "项目方向", "direction")["id"]
        todo = notes.add(p, "再看指标", "todo")["id"]
        user_idea = notes.add(p, "给定时间窗口", "idea", by="human", via="dashboard")["id"]
        rows = {r["id"]: r for r in self.views.thoughts()}
        self.assertNotIn(direction, rows)
        self.assertNotIn(todo, rows)
        self.assertEqual("human", rows[user_idea]["proposed_by"])
        notes.change(p, todo, "delete")
        self.assertIn(todo, [r["id"] for r in self.views.thoughts() if r["deleted_at"]])
        with self.assertRaises(RHError):
            records.curate(p, [direction], "origin", "ai")
        notes.change(p, todo, "restore")
        self.assertNotIn(todo, [r["id"] for r in self.views.thoughts()])

    def test_invalid_batch_is_rejected_before_any_change(self):
        p = self.project
        records.create(p, "decision", "保留决策")
        records.create(p, "task", "保留任务")
        records.create(p, "obs", "保留现象")
        for invalid in ("D001", "T001", "OBS-001", "EXP-001", "Q999", "N0001", "../H001", {}):
            with self.assertRaises(RHError):
                records.curate(p, [self.q, invalid], "delete")
        for ids, op in (([], "delete"), (self.q, "delete"), ([self.i], "purge"),
                        ([self.i], "restore"), ([self.q], "origin")):
            with self.assertRaises(RHError):
                records.curate(p, ids, op)
        self.assertEqual({}, records.thought_settings(p))
        records.curate(p, [self.q], "delete")
        with self.assertRaises(RHError):
            records.curate(p, [self.i, self.q], "delete")
        self.assertEqual([self.q], list(records.thought_settings(p)))
        self.assertEqual("D001", self.views.summary(requested_advice=True)["advice"][0]["ref"])

    def test_restore_note_keeps_pins_and_links_and_appends_history(self):
        p = self.project
        notes.change(p, "N0001", "pin")
        notes.change(p, "N0001", "delete")
        self.assertEqual("deleted", inquiry.threads(p)[0]["evidence"][0]["kind"])
        self.assertNotIn("要考虑时序吗", notes.md_path(p).read_text())
        self.assertTrue(any(r["id"] == "N0001" and r["deleted_at"] for r in self.views.thoughts()))
        self.assertFalse([m for m in workspace.check(p) if "不存在" in m["msg"]])
        records.update(p, self.q, fields={"status": "exploring"})
        notes.change(p, "N0001", "restore")
        self.assertEqual(["add", "pin", "delete", "restore"], [e["op"] for e in notes.read_events(p)])
        self.assertEqual("note", inquiry.threads(p)[0]["evidence"][0]["kind"])
        self.assertTrue(notes.list_notes(p)[0]["pinned"])
        self.assertIn("要考虑时序吗", notes.md_path(p).read_text())
        with self.assertRaises(RHError):
            notes.change(p, "N0001", "restore")

    def test_bad_state_is_not_overwritten(self):
        path = self.project / ".research/thoughts.json"
        path.write_text(json.dumps(["invalid"]))
        with self.assertRaises(RHError):
            records.curate(self.project, [self.q], "delete")
        self.assertEqual(["invalid"], json.loads(path.read_text()))
