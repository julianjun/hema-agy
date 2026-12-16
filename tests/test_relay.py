"""The relay between an author (Gemini / Claude / Agy), the local reviewer and the researcher,
and the public hub that lets cloud assistants read the project. All local: a bare git repository
stands in for GitHub."""
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

from rh import boardmd, briefing, capacity, consult, hub, ledger, records, relay
from rh.dashboard.server import Views
from rh.util import RHError, write_json
from tests.test_consult import GOOD_REPLY, LineCase
from tests.test_gradients import fixture, sample_reply

REVISED = """### 回应审稿
- E2：不接受。随机抖动正是要排除采集差异，真实来源差异会混进样本构成的变化。
  另附一篇做法相同的工作。

### 实验建议
#### E2 颜色扰动下的稳定性
- 一句话：只改颜色，看哪种读出更稳。
- 为什么做：检验汇总位置是否在记颜色，同时排除样本构成的影响。
- 大概怎么做：1）同一批图只改颜色 2）比较两种读出的变化 3）再用一组真实来源差异作对照
- 看到什么算意外：平均读出反而更不稳。
- 来自哪一路：大胆尝试
- 胆量：大胆
- 代价：约一小时，单卡
- 参考：https://papers.example.org/g [读过原文]

### 术语小抄
- CLS：整张图的汇总位置
"""


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class RelayCase(LineCase):
    def review(self, cid, items, final=False):
        write_json(self.project / "scratch/review.json", dict(
            consult=cid, items=items, summary="方向认同，颜色那项的对照有分歧",
            strengths="逐层对比最可能撞出意外，颜色扰动是好的大胆尝试"))
        return consult.review(self.project, cid, "scratch/review.json", final=final)

    def adopt_all_but(self, dispute):
        return [dict(id="D1", stance="adopt", note="作为主问题"),
                dict(id="E1", stance="adapt", note="保留核心", change="种子从 1 个改为 3 个：一次分不清波动"), dispute]


class BounceOnceTest(RelayCase):
    dispute = dict(id="E2", stance="disagree", kind="uninterpretable", advisor_view="随机改颜色",
                   local_view="随机抖动可能改变了形态线索，结果无法归因到颜色", question="颜色扰动用随机抖动，还是真实来源差异？")

    def test_first_dispute_goes_back_to_the_author_then_to_the_researcher(self):
        p = self.project
        c = consult.build(p, self.round)
        self.assertEqual(relay.baton(p, c["id"])["step"], 0)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        b = relay.baton(p, c["id"])
        self.assertEqual((b["step"], b["send_to"]), (1, relay.LOCAL))
        first = self.review(c["id"], self.adopt_all_but(self.dispute))
        self.assertTrue(first["returned"])
        self.assertEqual(first["decisions_created"], [])
        self.assertEqual(records.list_records(p, "decision", "open"), [])
        row = consult.detail(p, c["id"])
        self.assertEqual(row["status"], "returned")
        for needle in ("逐层对比最可能撞出意外", "结果无法归因到颜色", "种子从 1 个改为 3 个", "唯一一次", "不要盲从", "回应审稿"):
            self.assertIn(needle, row["return_text"])
        b = relay.baton(p, c["id"])
        self.assertEqual((b["step"], b["send_to"]), (2, consult.DEFAULT_ADVISOR))
        self.assertIn("结果无法归因到颜色", b["message"])
        with self.assertRaisesRegex(RHError, "已退回"):
            self.review(c["id"], self.adopt_all_but(self.dispute))
        from tests.test_consult import card
        with self.assertRaisesRegex(RHError, "退回"):
            self.submit(self.evidence([card("逐层对比")]))

        consult.save_reply(p, c["id"], REVISED)
        parsed = consult.detail(p, c["id"])["parsed"]
        self.assertEqual(sorted(parsed["items"]), ["D1", "E1", "E2"])  # the answer is not a new proposal
        self.assertIn("不接受", parsed["responses"]["E2"])
        self.assertEqual(parsed["items"]["E2"]["steps"][2], "再用一组真实来源差异作对照")
        self.assertEqual(parsed["glossary"], {"CLS": "整张图的汇总位置"})
        self.assertEqual(relay.baton(p, c["id"])["step"], 3)
        final = self.review(c["id"], self.adopt_all_but(self.dispute))
        self.assertFalse(final["returned"])
        did = final["decisions_created"][0]
        decision = records.load(p, did)[0]
        self.assertIn("不接受", decision["views"][0]["text"])
        b = relay.baton(p, c["id"])
        self.assertEqual((b["step"], b["decisions"]), (4, [did]))

    def test_objections_are_few_typed_and_never_about_ideal_conditions(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        untyped = dict(self.dispute)
        untyped.pop("kind")
        with self.assertRaisesRegex(RHError, "理想条件"):
            self.review(c["id"], self.adopt_all_but(untyped))
        many = [dict(self.dispute, id=i) for i in ("D1", "E1", "E2")]
        self.assertTrue(self.review(c["id"], many)["returned"])
        write_json(p / "scratch/review.json", dict(consult=c["id"], items=[], summary="整体认同方向，没有别的意见"))
        consult.save_reply(p, c["id"], REVISED)
        with self.assertRaisesRegex(RHError, "strengths"):
            consult.review(p, c["id"], "scratch/review.json")
        self.assertLessEqual(consult.MAX_OBJECTIONS, 3)

    def test_too_many_objections_are_refused(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY + "\n#### E3 第三项\n- 一句话：x\n")
        disputes = [dict(self.dispute, id=i) for i in ("D1", "E1", "E2", "E3")]
        with self.assertRaisesRegex(RHError, "最多 3 条"):
            self.review(c["id"], disputes)

    def test_draft_keeps_the_authors_words(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        self.review(c["id"], self.adopt_all_but(dict(id="E2", stance="adopt", note="照做")))
        data = consult.draft(p, c["id"])
        runs = {r["from_advisor"]: r for r in data["runs"]}
        self.assertEqual(runs[c["id"] + "#E1"]["plain"], "比较每一层两种读出方式的效果。")
        self.assertEqual(runs[c["id"] + "#E1"]["changes"], "种子从 1 个改为 3 个：一次分不清波动")
        self.assertEqual(runs[c["id"] + "#E2"]["changes"], "原样采用")
        self.assertEqual(runs[c["id"] + "#E2"]["lane"], "bold")


    def test_the_researchers_words_always_reach_the_author(self):
        p = self.project
        c = consult.build(p, self.round)
        consult.save_reply(p, c["id"], GOOD_REPLY)
        self.review(c["id"], self.adopt_all_but(self.dispute))  # the one AI exchange is used here
        consult.save_reply(p, c["id"], REVISED)
        write_json(p / "scratch/review.json", dict(
            consult=c["id"], items=self.adopt_all_but(self.dispute), summary="方向认同，仍有一处分歧需要它再想想",
            strengths="逐层对比最可能撞出意外", researcher="颜色那项我更想看真实的染色差异，\n随机抖动可以先放一放。"))
        again = consult.review(p, c["id"], "scratch/review.json")
        self.assertTrue(again["returned"])
        row = consult.detail(p, c["id"])
        self.assertEqual(row["returns"], 2)
        self.assertLess(row["return_text"].index("研究员的原话"), row["return_text"].index("值得做的地方"))
        self.assertIn("> 随机抖动可以先放一放。", row["return_text"])
        self.assertNotIn("唯一一次", row["return_text"])
        with self.assertRaisesRegex(RHError, "原话"):
            write_json(p / "scratch/review.json", dict(
                consult=c["id"], items=[], summary="x" * 10, strengths="y" * 10, researcher="z" * 3001))
            consult.save_reply(p, c["id"], REVISED)
            consult.review(p, c["id"], "scratch/review.json")


class ChannelTest(RelayCase):
    def test_agy_writes_into_the_packet_inbox(self):
        p = self.project
        consult.set_default_channel(p, "agy")
        c = consult.build(p, self.round)
        self.assertEqual(c["channel"], "agy")
        b = relay.baton(p, c["id"])
        self.assertIn("inbox/agy-1.md", b["message"])
        self.assertIn("--inbox", b["then"])
        with self.assertRaisesRegex(RHError, "没找到"):
            consult.import_reply(p, c["id"], inbox=True)
        inbox = consult.inbox_dir(p, c["id"])
        inbox.mkdir()
        (inbox / "agy-1.md").write_text(GOOD_REPLY, encoding="utf-8")
        saved = consult.import_reply(p, c["id"], inbox=True)
        self.assertEqual(saved["n_items"], 3)
        with self.assertRaisesRegex(RHError, "没找到"):
            consult.import_reply(p, c["id"], inbox=True)  # the same file is never saved twice

    def test_claude_without_a_hub_gets_the_full_text(self):
        p = self.project
        c = consult.build(p, self.round, to="claude")
        b = relay.baton(p, c["id"])
        self.assertIn("#### E1", b["message"])
        self.assertIn("粘贴", b["then"])
        with self.assertRaises(RHError):
            consult.set_default_channel(p, "chatgpt")

    def test_switching_author_when_agy_runs_out_of_quota(self):
        p = self.project
        consult.set_default_channel(p, "agy")
        c = consult.build(p, self.round)
        self.assertIn("--to", relay.render(relay.baton(p, c["id"])))
        out = self.cli("relay", c["id"], "--to", "gemini")
        self.assertIn("#### E1", out)  # the full prompt, ready to paste into the web page
        row = consult.detail(p, c["id"])
        self.assertEqual((row["channel"], row["previous"]), ("gemini", consult.CHANNELS["agy"]))
        self.assertEqual(consult.default_channel(p), "agy")  # the default is the researcher's, untouched
        consult.save_reply(p, c["id"], GOOD_REPLY)
        with self.assertRaisesRegex(RHError, "不需要换人"):
            consult.reroute(p, c["id"], "claude")


class HarvestCheckTest(RelayCase):
    def setUp(self):
        super().setUp()
        self.rows = fixture(self.round)
        mocked = patch.object(ledger, "list_exps", return_value=self.rows)
        mocked.start()
        self.addCleanup(mocked.stop)

    def check(self, cid, items, summary="数字核对过"):
        write_json(self.project / "scratch/check.json", dict(consult=cid, summary=summary, items=items))
        return consult.check(self.project, cid, "scratch/check.json")

    def test_fact_slips_go_back_once_and_readings_stay_side_by_side(self):
        p = self.project
        c = consult.build(p, self.line, results=True)
        self.assertIn("收获与小结", consult.detail(p, c["id"])["prompt"])
        reply = sample_reply(c)
        reply["story"] = "两组方向相反，可能是一个值得写的现象"
        consult.save_reply(p, c["id"], json.dumps(reply))
        self.assertEqual(relay.baton(p, c["id"])["step"], 1)
        with self.assertRaisesRegex(RHError, "fix / fact / note"):
            self.check(c["id"], [dict(exp="EXP-001", kind="wrong", text="方向读反了")])
        first = self.check(c["id"], [dict(exp="EXP-001", kind="fact", text="方向读反了，账本里是下降"),
                                     dict(exp="EXP-002", kind="note", text="我认为也可能是样本构成")])
        self.assertTrue(first["returned"])
        b = relay.baton(p, c["id"])
        self.assertEqual(b["step"], 2)
        self.assertIn("方向读反了", b["message"])
        reply["items"][0]["explanation"] = "更正：EXP-003 运行失败"
        consult.save_reply(p, c["id"], json.dumps(reply))
        row = consult.detail(p, c["id"])
        self.assertIn("first_analysis", row)
        self.assertEqual(row["analysis"]["story"], "两组方向相反，可能是一个值得写的现象")
        second = self.check(c["id"], [dict(exp="EXP-001", kind="fact", text="仍有出入")])
        self.assertFalse(second["returned"])
        self.assertEqual(consult.detail(p, c["id"])["status"], "checked")
        self.assertEqual(relay.baton(p, c["id"])["step"], 3)


    def test_small_slips_are_fixed_in_the_authors_words_and_the_original_is_kept(self):
        p = self.project
        c = consult.build(p, self.line, results=True)
        reply = sample_reply(c)
        reply["summary"] = "前两组方向相反，第三组提升了 12 个点，非常惊艳"
        consult.save_reply(p, c["id"], json.dumps(reply))
        big = dict(exp="summary", kind="fix", field="summary", find="12 个点",
                   replace="x" * 200, text="账本里第三组运行失败")
        with self.assertRaisesRegex(RHError, "fact 退回"):
            self.check(c["id"], [big])
        with self.assertRaisesRegex(RHError, "恰好一处"):
            self.check(c["id"], [dict(big, find="二十个点", replace="没有结果")])
        self.assertEqual(consult.detail(p, c["id"])["status"], "imported")  # nothing half-written
        out = self.check(c["id"], [dict(big, find="第三组提升了 12 个点", replace="第三组运行失败、没有可用读数"),
                                   dict(exp="EXP-002", kind="note", text="也可能是样本构成不同")])
        self.assertFalse(out["returned"])
        self.assertEqual(out["fixed"], 1)
        row = consult.detail(p, c["id"])
        self.assertEqual(row["analysis"]["summary"], "前两组方向相反，第三组运行失败、没有可用读数，非常惊艳")
        self.assertEqual(row["author_analysis"]["summary"], reply["summary"])  # the author's words stay on record
        self.assertIn("更正 1 处", consult.state_label(row))
        text = consult.render(row)
        self.assertIn("本地助手更正", text)
        self.assertIn("也可能是样本构成不同", text)

    def test_suggested_fixes_ride_along_when_a_reading_goes_back(self):
        p = self.project
        c = consult.build(p, self.line, results=True)
        consult.save_reply(p, c["id"], json.dumps(sample_reply(c)))
        out = self.check(c["id"], [dict(exp="EXP-001", kind="fact", text="方向读反了"),
                                   dict(exp="EXP-002", kind="fix", field="explanation", find="回看",
                                        replace="复看", text="账本里写的是复看")])
        self.assertTrue(out["returned"])
        self.assertEqual(out["fixed"], 0)
        row = consult.detail(p, c["id"])
        self.assertNotIn("author_analysis", row)
        self.assertIn("「回看」→「复看」", row["return_text"])


class BriefingTest(RelayCase):
    def test_copy_explains_the_exact_pending_runs_even_without_a_hub(self):
        from tests.test_consult import card
        p = self.project
        with self.assertRaisesRegex(RHError, "待批准"):
            briefing.build(p, self.round)
        evidence = self.evidence([card("第一项", inputs="甲库训练，乙库外测"),
                                  card("第二项", lane="bold", test="同一批图配对，按涂片汇总")])
        evidence["outline"]["branches"].append(dict(key="later", question="下一轮问题", scope="open",
                                                     contrast="未选择的其他角度"))
        self.submit(evidence)
        before = records.load(p, self.round)[0]
        version = records.review_version(before)
        view = Views(p)
        b = view.relay(self.round, version)
        self.assertEqual((b["version"], b["count"], b["short"]), (version, 2, ""))
        text = b["message"]
        self.assertEqual(self.cli("relay", self.round).strip(), text)
        self.assertEqual(json.loads(self.cli("relay", self.round, "--json")), b)
        for needle in ("我想知道冻结模型", "先设计第一轮", "本轮共 2 项", "1. 第一项", "2. 第二项",
                       "甲库训练，乙库外测", "同一批图配对，按涂片汇总", "单卡两小时", "测试集不调参",
                       "为什么", "变差", "最小修改", "可直接转给 GPT", briefing.label(before)):
            self.assertIn(needle, text)
        self.assertNotIn("下一轮问题", text)
        self.assertIn("不授权实验", b["then"])
        self.assertIn("我的明确要求优先", b["then"])
        self.assertEqual(records.load(p, self.round)[0], before)
        self.assertEqual(consult.list_consults(p), [])
        self.assertFalse(ledger.list_exps(p))
        approval = next(a for a in view.summary()["attention"] if a["id"] == self.round)
        row = next(t for t in view.dispatches()["dispatches"] if t["id"] == self.round)
        self.assertEqual(approval["briefing"], row["briefing"])
        self.assertEqual(approval["briefing"]["tag"], briefing.label(before))
        self.assertNotIn("message", row["briefing"])
        records.feedback_task(p, self.round, "改用丙库，先给我看")
        with self.assertRaisesRegex(RHError, "待批准"):
            view.relay(self.round, version)
        self.assertNotIn("拍板前可复制", boardmd.render(p))

    def test_final_adaptations_go_to_gemini_without_changing_the_author(self):
        from tests.test_consult import card
        p = self.project
        cid = consult.build(p, self.round, to="claude")["id"]
        consult.save_reply(p, cid, GOOD_REPLY)
        self.review(cid, self.adopt_all_but(dict(id="E2", stance="defer", note="本轮不做")))
        self.submit(self.evidence([card("最后定的读出比较", from_advisor=cid + "#E1", changes="改成三个种子")]))
        b = relay.for_copy(p, cid)
        self.assertEqual(b["send_to"], consult.CHANNELS["gemini"])
        self.assertEqual(b["message"], briefing.build(p, self.round)["message"])
        self.assertIn("最后定的读出比较", b["message"])
        self.assertIn("改成三个种子", b["message"])
        self.assertNotIn("颜色扰动下的稳定性", b["message"])
        self.assertNotIn("换人执笔", self.cli("relay", cid))
        self.assertEqual(consult.detail(p, cid)["channel"], "claude")
        self.assertFalse(relay.active(p)[0]["send_to"])
        self.assertFalse(any(a["kind"] == "advisor_courier" for a in Views(p).summary()["attention"]))


class HubTest(RelayCase):
    def setUp(self):
        super().setUp()
        self.remote = self.tmp / "remote.git"
        git("init", "-q", "--bare", "-b", "main", str(self.remote))
        self.co = self.tmp / "hubco"
        git("clone", "-q", str(self.remote), str(self.co))
        for k, v in (("user.email", "t@example.org"), ("user.name", "t")):
            git("config", k, v, cwd=self.co)
        (self.co / "README.md").write_text("hub\n", encoding="utf-8")
        git("add", "README.md", cwd=self.co)
        git("commit", "-q", "-m", "init", cwd=self.co)
        git("push", "-q", "origin", "HEAD:main", cwd=self.co)
        git("branch", "-q", "-u", "origin/main", cwd=self.co)
        self.cfg = hub.setup(self.project, "https://github.com/owner/name", str(self.co), mirror="projects/demo")

    def test_push_publishes_the_record_and_blocks_what_must_stay(self):
        p = self.project
        (p / "src").mkdir(exist_ok=True)
        (p / "src" / "model.py").write_text("print('ok')\n", encoding="utf-8")
        (p / "src" / "weights.pt").write_bytes(b"\0" * 10)
        c = consult.build(p, self.round)
        self.assertIn("已推送", c["hub"])
        log = git("log", "--oneline", "origin/main", cwd=self.co)
        self.assertIn("交给", log)
        mirror = self.co / "projects/demo"
        prompt = (mirror / "research/consult" / c["id"] / "PROMPT.md").read_text(encoding="utf-8")
        self.assertIn("https://github.com/owner/name/blob/main/projects/demo/BOARD.md", prompt)
        self.assertIn("这条主线的完整研究脉络", prompt)
        board = (mirror / "BOARD.md").read_text(encoding="utf-8")
        for needle in ("接力进度", c["id"], "研究主线与轮次", self.line):
            self.assertIn(needle, board)
        self.assertTrue((mirror / "src/model.py").is_file())
        self.assertFalse((mirror / "src/weights.pt").exists())
        self.assertNotIn(str(p), prompt)
        b = relay.baton(p, c["id"])
        self.assertIn("projects/demo/research/consult/%s/PROMPT.md" % c["id"], b["short"])
        self.assertIsNone(hub.stale(p))
        prefix = "https://github.com/owner/name/blob/main/"
        for label, url in hub.reading_list(p, self.line, c["id"]):
            if label not in ("研究员笔记", "已核验的文献台账"):  # this tiny project has neither yet
                self.assertTrue((self.co / url[len(prefix):]).is_file(), label + " " + url)
        again = hub.push(p)
        self.assertFalse(again["pushed"])

    def test_a_plan_sent_for_review_reaches_the_hub_without_being_asked(self):
        from tests.test_consult import card
        write_json(self.project / "scratch/plan.json", self.evidence([card("逐层对比")]))
        output = self.cli("task", "plan", self.round, "--summary", "比较几种读出方式", "--design", "同一冻结模型",
                 "--cost", "单卡两小时", "--guardrail", "测试集不调参", "--evidence", "scratch/plan.json")
        self.assertIn("方案送审", git("log", "-1", "--format=%s", "origin/main", cwd=self.co))
        board = (self.co / "projects/demo/BOARD.md").read_text(encoding="utf-8")
        self.assertIn("批准方案 " + self.round, board)
        task = records.load(self.project, self.round)[0]
        self.assertIn(briefing.summary_prompt(task), output)
        self.assertIn(briefing.summary_prompt(task), board)
        b = briefing.build(self.project, self.round)
        self.assertIn(briefing.label(task), b["short"])
        self.assertIn("projects/demo/BOARD.md", b["message"])
        path = records.find_record(self.project, self.round).relative_to(self.project)
        self.assertIn("projects/demo/" + str(path), b["short"])
        self.assertTrue((self.co / "projects/demo" / path).is_file())
        self.assertTrue(briefing.card(self.project, task)["published"])

        # A second edit can be visible on disk long before the new commit reaches GitHub.
        self.submit(self.evidence([card("新一版对照")]))
        hub.push(self.project, dry_run=True)
        with self.assertRaisesRegex(RHError, "刷新"):
            Views(self.project).relay(self.round, b["version"])
        current = briefing.build(self.project, self.round)
        self.assertEqual(current["short"], "")
        self.assertIn("尚未确认", current["how"])
        self.assertIn("新一版对照", current["message"])
        self.assertNotIn("逐层对比", current["message"])
        self.assertTrue(hub.push(self.project)["pushed"])
        self.assertTrue(briefing.build(self.project, self.round)["short"])

    def test_sync_reminder_uses_the_record_state_when_clocks_differ(self):
        # A network share can timestamp files minutes ahead of the application host.
        p = self.project
        with patch.object(hub, "now_iso", return_value="2000-01-01T00:00:00+00:00"):
            self.assertTrue(hub.push(p)["pushed"])
        self.assertIsNone(hub.stale(p))
        (p / "research" / "new.md").write_text("新增记录\n", encoding="utf-8")
        self.assertIn("有新变化", hub.stale(p))
        self.assertTrue(hub.push(p)["pushed"])
        self.assertIsNone(hub.stale(p))

    def test_capacity_checks_both_inclusive_limits_and_counts_duplicate_paths(self):
        self.assertFalse(capacity.measure({"a": 79_999_999})["near"])
        self.assertTrue(capacity.measure({"a": 80_000_000})["near"])
        files = {str(i): 20_000 for i in range(5000)}
        self.assertFalse(capacity.require_fit(capacity.measure(files))["over"])
        self.assertTrue(capacity.measure(dict(files, extra=0))["over"])
        self.assertTrue(capacity.measure({"one": 100_000_001})["over"])
        self.assertTrue(capacity.measure({str(i): 0 for i in range(4000)})["near"])

    def test_hub_capacity_includes_the_rest_of_the_repo_even_in_dry_run(self):
        p = self.project
        before = git("rev-parse", "HEAD", cwd=self.co)
        # The existing README outside the mirror also counts. A refusal must not stage anything.
        with patch.object(capacity, "MAX_FILES", 1):
            for dry_run in (True, False):
                with self.assertRaisesRegex(RHError, "超出导入上限"):
                    hub.push(p, dry_run=dry_run)
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.co), before)
        self.assertFalse(git("diff", "--cached", "--name-only", cwd=self.co).strip())
        with patch.object(capacity, "MAX_BYTES", 1):
            with self.assertRaisesRegex(RHError, "超出导入上限"):
                hub.push(p)
        result = hub.push(p)
        self.assertEqual(result["capacity"], capacity.inspect(self.co))
        self.assertEqual(result["capacity"], capacity.inspect(self.co, paths=self.cfg["paths"]))

    def test_retry_of_identical_export_pushes_only_the_failed_commit(self):
        original = hub._git

        def offline(co, *args, **kwargs):
            if args[0] == "push":
                return subprocess.CompletedProcess(args, 1, "", "rejected")
            return original(co, *args, **kwargs)

        with patch.object(hub, "_git", side_effect=offline):
            with self.assertRaisesRegex(RHError, "推送失败"):
                hub.push(self.project)
        head = git("rev-parse", "HEAD", cwd=self.co)
        self.assertIn("尚未推送", hub.stale(self.project))
        with patch.object(hub, "export", return_value={}):
            self.assertTrue(hub.push(self.project)["pushed"])
            self.assertFalse(hub.push(self.project)["pushed"])
        self.assertEqual(git("rev-parse", "origin/main", cwd=self.co), head)
        self.assertIsNone(hub.stale(self.project))

    def test_secrets_and_data_files_stop_the_push(self):
        p = self.project
        (p / "research" / "leak.md").write_text("token ghp_" + "a" * 36 + "\n", encoding="utf-8")
        hub.push(p)  # the built-in export leaves it on the server and says so
        mirror = self.co / "projects/demo"
        self.assertFalse((mirror / "research/leak.md").exists())
        self.assertIn("research/leak.md", (mirror / "README.md").read_text(encoding="utf-8"))
        (self.co / "projects/demo/notes.md").write_text("ghp_" + "b" * 36, encoding="utf-8")
        with patch.object(hub, "export", return_value={"files": 0, "skipped": 0}):
            with self.assertRaisesRegex(RHError, "疑似凭据"):
                hub.push(p)  # a second line of defence for custom exporters
        self.assertNotIn("notes.md", git("ls-tree", "-r", "--name-only", "origin/main", cwd=self.co))
        (self.co / "projects/demo/notes.md").unlink()
        (p / "research" / "leak.md").unlink()
        (self.tmp / "x.nii.gz").write_bytes(b"x")
        self.assertEqual(hub.blocked(self.tmp / "x.nii.gz", "x.nii.gz"), "压缩包或医学影像")
        img = self.tmp / "cases" / "a.png"
        img.parent.mkdir()
        img.write_bytes(b"x")
        self.assertIn("逐样本", hub.blocked(img, "experiments/EXP-001/cases/a.png"))
        self.assertEqual(hub.blocked(img, "experiments/EXP-001/figures/a.png"), "")
        (p / "research" / "more.md").write_text("新的笔记\n", encoding="utf-8")
        self.assertTrue(hub.push(p)["pushed"])

    def test_claude_replies_come_back_through_a_branch(self):
        p = self.project
        c = consult.build(p, self.round, to="claude")
        b = relay.baton(p, c["id"])
        self.assertIn("projects/review/%s-1.md" % c["id"], b["message"])
        other = self.tmp / "claude"
        git("clone", "-q", str(self.remote), str(other))
        for k, v in (("user.email", "c@example.org"), ("user.name", "c")):
            git("config", k, v, cwd=other)
        target = other / "projects/review" / ("%s-1.md" % c["id"])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(GOOD_REPLY, encoding="utf-8")
        git("checkout", "-q", "-b", "claude/relay", cwd=other)
        git("add", ".", cwd=other)
        git("commit", "-q", "-m", "reply", cwd=other)
        git("push", "-q", "origin", "claude/relay", cwd=other)
        saved = consult.import_reply(p, c["id"], branch="claude/relay")
        self.assertEqual(saved["n_items"], 3)
        with self.assertRaisesRegex(RHError, "分支名"):
            consult.import_reply(p, c["id"], branch="../x")

    def test_open_sharing_shows_all_constraints_to_the_author(self):
        from rh import constraints
        p = self.project
        constraints.add(p, "每次探索不超过两小时", "compute", public=False)
        prompt = (p / consult.build(p, self.round, push=False)["dir"] / "PROMPT.md").read_text(encoding="utf-8")
        self.assertIn("每次探索不超过两小时", prompt)
        hub.setup(p, "https://github.com/owner/name", str(self.co), mirror="projects/demo", share="guarded")
        prompt = (p / consult.build(p, self.round, push=False)["dir"] / "PROMPT.md").read_text(encoding="utf-8")
        self.assertNotIn("每次探索不超过两小时", prompt)

    def test_compute_policy_reaches_the_author_and_local_reviewer_without_changing_old_packets(self):
        from rh.util import read_doc, write_doc
        p = self.project
        charter = p / "research/project.md"
        meta, body = read_doc(charter)
        policy = "默认四卡并行排队，CPU 按需使用，避免过度简化。"
        write_doc(charter, dict(meta, compute=policy), body)
        self.cli("relay", "budget", "6", "小时")
        for args in [("budget",), ("rules", "--for", "plan")]:
            self.assertIn(policy, self.cli("relay", *args))
        cid = consult.build(p, self.round, push=False)["id"]
        prompt = relay.baton(p, cid)["message"]
        self.assertIn(policy, prompt.split("## 四、")[0])
        consult.save_reply(p, cid, GOOD_REPLY.replace("本轮合计约 1 小时", "本轮合计 361 分钟"))
        for message in consult.followup_texts(p, cid).values():
            self.assertIn(policy, message.split("## 附录")[0])
        consult.save_reply(p, cid, GOOD_REPLY)
        self.assertIn(policy, relay.baton(p, cid)["message"])
        self.review(cid, self.adopt_all_but(BounceOnceTest.dispute))
        self.assertIn(policy, relay.baton(p, cid)["message"].split("## 附录")[0])
        self.cli("relay", "budget", "5", "小时")
        consult.save_reply(p, cid, GOOD_REPLY)
        message = relay.baton(p, cid)["message"]
        self.assertIn("原包按 6 小时", message)
        self.assertIn("整轮不超过 5 小时", message)
        self.assertEqual(consult.detail(p, cid)["prompt"], prompt)
        hub.setup(p, "https://github.com/owner/name", str(self.co), mirror="projects/demo", share="guarded")
        self.assertNotIn(policy, self.cli("relay", "rules", "--for", "plan"))
        guarded = consult.build(p, self.round, push=False)
        self.assertNotIn(policy, relay.baton(p, guarded["id"])["message"])

    def test_setup_refuses_bad_settings(self):
        with self.assertRaises(RHError):
            hub.setup(self.project, "not a url", str(self.co))
        with self.assertRaises(RHError):
            hub.setup(self.project, "https://github.com/o/n", str(self.tmp))
        with self.assertRaises(RHError):
            hub.setup(self.project, "https://github.com/o/n", str(self.co), mirror="../out")
        (self.co / "projects/other").mkdir(parents=True)
        (self.co / "projects/other/keep.md").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(RHError, "拒绝覆盖"):
            hub.export(self.project, self.co / "projects/other")


class BoardTest(RelayCase):
    def test_board_lists_relay_and_lines_without_a_hub(self):
        consult.build(self.project, self.round)
        text = boardmd.render(self.project)
        self.assertIn("出方案", text)
        self.assertIn(self.line, text)
        self.assertIn("先设计第一轮", text)
        self.assertIn(self.line, boardmd.lines(self.project))
        out = self.cli("relay")
        self.assertIn("现在：把方案提示词转给", out)
        self.assertIn("没有配置", self.cli("hub", "links"))
        self.assertIn("#### E1", self.cli("relay", "C001"))
        self.assertIn("agy", self.cli("relay", "author", "agy"))
        self.assertEqual(consult.default_channel(self.project), "agy")
        os.environ.pop("RH_HUB_OFF", None)
