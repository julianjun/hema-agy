"""Synthetic results only. No changes to actual experiments or approvals."""
import copy
import json
import re
from unittest.mock import patch

from rh import constraints, consult, gradients, ledger, notes, records, status, story
from rh.dashboard.server import Views
from rh.util import RHError, read_doc, write_doc, write_json
from tests.test_consult import LineCase, GOOD_REPLY, card


def fixture(tid):
    names = ["意外变好", "意外变差", "运行中断", "准备", "在跑"]
    return [dict(id="EXP-%03d" % i, title=title, task=tid, kind="probe", status=state,
                 _dir="experiments/EXP-%03d" % i, expectation={"text": "原先预计相同"},
                 command="DO-NOT-COPY", human_digest=dict(category="infra" if i == 4 else "research",
                 why_human="验证两种读出差别", how_brief="同一批输入比较", takeaway="合成示例，差异仅出现在一组"),
                 metrics={"overall": {"score": i / 10}})
            for i, (title, state) in enumerate(zip(names, ["succeeded", "succeeded", "failed", "succeeded", "running"]), 1)]


def sample_reply(c):
    return {"consult": c["id"], "task": c["task"], "summary": "前两组方向相反，第三组没有可用结果",
            "items": [dict(exp=eid, explanation="回看 " + eid, surprise="未必符合预期",
                           gradient="" if eid.endswith("3") else "分组差异 " + eid, limit="尚不能确定原因")
                      for eid in reversed(c["experiments"])]}


class ResultsTest(LineCase):
    def setUp(self):
        super().setUp()
        self.rows = fixture(self.round)
        mocked = patch.object(ledger, "list_exps", return_value=self.rows)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.c = consult.build(self.project, self.line, results=True)
        self.reply = sample_reply(self.c)

    def save(self, reply):
        return consult.save_reply(self.project, self.c["id"], json.dumps(reply))

    def test_round_only_and_no_planning_effect(self):
        p, c = self.project, self.c
        self.assertEqual(c["experiments"], ["EXP-001", "EXP-002", "EXP-003"])
        txt = consult.detail(p, c["id"])["prompt"]
        for word in ("原先预计相同", "第一轮", "同一批输入比较", "0.1", "运行失败", "不设计下一轮", "EXP-003"):
            self.assertIn(word, txt)
        for word in ("EXP-004", "EXP-005", "DO-NOT-COPY", "#### E1"):
            self.assertNotIn(word, txt)
        original = copy.deepcopy(self.rows)
        task = records.load(p, self.round)[0]
        fence = chr(96)*3
        saved = consult.save_reply(p, c["id"], fence+"json\n"+json.dumps(self.reply)+"\n"+fence)
        self.assertEqual((saved["n_items"], saved["n_gradients"]), (3, 2))
        self.assertEqual(self.save(self.reply), saved)
        self.assertEqual(len(gradients.entries(p)), 2)
        self.assertFalse(consult.check_plan(p, task, {"branches":[]})["consults"])
        self.assertEqual(records.load(p, self.round)[0], task)
        self.assertEqual(original, self.rows)
        data = Views(p).dispatches()
        self.assertFalse(data["consults"])
        result = data["result_packets"][0]["analysis"]
        self.assertEqual(result["items"]["EXP-001"]["explanation"], "回看 EXP-001")
        self.assertEqual(result["summary"], self.reply["summary"])
        self.assertIn("分组差异 EXP-002", story.render(story.line(p, self.line)))
        self.assertIn("EXP-001", self.cli("gradient", "list", self.line))
        with self.assertRaises(RHError):
            self.save(dict(self.reply, summary="试图另写解读"))

    def test_incomplete_or_wrong_reply_is_atomic(self):
        items = self.reply["items"]
        for changes in (dict(task="T999"), dict(consult="C999"), dict(items=items[:-1]),
                        dict(items=items+items[:1]), dict(plan="下一轮"), dict(items=[dict(items[0], exp="EXP-005")]+items[1:])):
            with self.assertRaises(RHError):
                self.save(dict(self.reply, **changes))
            self.assertEqual(consult.detail(self.project, self.c["id"])["status"], "built")
        self.assertFalse(gradients.entries(self.project))
        self.rows[0]["metrics"]["overall"]["score"] = 0.88
        with self.assertRaisesRegex(RHError, "已修改"):
            self.save(self.reply)

    def test_notes_pending_and_completion_are_distinct(self):
        p = self.project
        gradients.record(p, self.line, "我的整体判断", human=True)
        gradients.record(p, "EXP-002", "我的想法", human=True)
        mark = gradients.record(p, "EXP-001", "看小目标", True, human=True)
        self.assertEqual(mark, gradients.record(p, "EXP-001", "看小目标", True, human=True))
        self.assertIn("看小目标", status.render(status.compute(p, refresh=False)))
        self.assertIn(mark["id"], self.cli("gradient", "list", "--pending"))
        self.cli("gradient", "finish", mark["id"], "--text", "没有足够证据")
        self.assertFalse(gradients.entries(p, pending=True))
        with self.assertRaises(RHError):
            gradients.finish(p, mark["id"], "不能覆盖")
        rows = gradients.entries(p)
        self.assertEqual({x["line"] for x in rows}, {self.line})
        self.assertEqual({x["source"] for x in rows}, {"研究员", "本地助手"})
        self.assertEqual(len(rows), 3)
        with self.assertRaises(RHError):
            gradients.record(p, "EXP-004", "准备工作")

    def test_inactive_result_is_not_used(self):
        self.save(self.reply)
        gradients.record(self.project, "EXP-001", "待检查", True, human=True)
        self.rows.pop(0)
        self.assertFalse(gradients.entries(self.project))
        with self.assertRaises(RHError):
            consult.detail(self.project, self.c["id"])
        with self.assertRaises(RHError):
            self.save(self.reply)


class AdvisorEdgeTest(LineCase):
    def test_plain_clipboard_and_search_repetition(self):
        plain = re.sub(r"#+ ", "", GOOD_REPLY).replace("|", "\t")
        for reply in (plain, re.sub(r"#### ([DE]\d) ", r"- **\1：** ", GOOD_REPLY)):
            parsed = consult.parse(reply)
            self.assertEqual(set(parsed["items"]), {"D1", "E1", "E2"})
            self.assertEqual(consult.quality(parsed), [])
        repeated = re.sub(r"\| \d+ \| [^\n]+", "| 1 | 文献 | same query | here | result |", GOOD_REPLY)
        c = consult.build(self.project, self.round)
        for _ in range(2):
            consult.save_reply(self.project, c["id"], repeated)
        self.assertEqual(consult.detail(self.project, c["id"])["parsed"]["searches"], 1)

    def test_private_fields_and_note_echoes(self):
        p = self.project
        path = p/"research/project.md"
        meta, body = read_doc(path)
        meta.update(compute="PRIVATE-budget", deadline="PRIVATE-date", data_access="/home/user/test-data")
        write_doc(path, meta, body)
        constraints.import_project_fields(p)
        constraints.add(p, "PRIVATE-setting", public=False)
        notes.add(p, "好奇颜色 PRIVATE-setting /public/home/sample/test.csv", about=[self.round])
        c = consult.build(p, self.round)
        text = (p/c["dir"]/"PROMPT.md").read_text()
        self.assertIn("好奇颜色", text)
        for s in ("PRIVATE-", "/home/", "test.csv"):
            self.assertNotIn(s, text)

    def test_cross_line_reference_rejected(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        write_json(p/"scratch/review.json", dict(consult=c["id"], summary="逐条看过，采用第一项，其余暂缓",
                   strengths="第一项能直接区分两种解释，值得先做",
                   items=[dict(id=i, stance="adopt" if i=="E1" else "defer", note="本轮取舍") for i in ("D1","E1","E2")]))
        consult.review(p, c["id"], "scratch/review.json")
        other = records.create_dispatch(p, "独立主线", mode="mainline")["task_id"]
        with self.assertRaisesRegex(RHError, "当前主线"):
            consult.check_plan(p, records.load(p, other)[0], {"branches":[{"runs":[card("不应引用",from_advisor=c["id"]+"#E1")]}]})
