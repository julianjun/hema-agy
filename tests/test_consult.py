"""Readable round plans, the web advisor round trip, the line story and look requests."""
import contextlib
import io
import json
import struct
import threading
import unittest
import urllib.error
import urllib.request
import zlib

from rh import cli, consult, constraints, ledger, looks, notes, readable, records, story, workspace
from rh.dashboard import server
from rh.dashboard.server import Views
from rh.util import RHError, write_json
from tests._util import ProjectCase
from tests.test_planning import evidence_fixture

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

GOOD_REPLY = """## 检索记录
| # | 哪一路 | 实际查询词 | 在哪查 | 找到了什么（链接） |
|---|---|---|---|---|
| 1 | 文献 | readout position frozen encoder | 论文库 | https://papers.example.org/a |
| 2 | 文献 | layer probing | 论文库 | https://papers.example.org/b |
| 3 | 做法 | linear probe protocol per layer | 论文库 | https://papers.example.org/g |
| 4 | 做法 | pooling ablation same weights | 论文库 | https://papers.example.org/h |
| 5 | 数据 | public dataset grouping unit | 数据目录 | https://data.example.org/i |
| 6 | 数据 | dataset duplicates leakage | 数据目录 | https://data.example.org/j |
| 7 | 代码 | official eval script readout | 代码库 | https://code.example.org/c |
| 8 | 代码 | feature extractor return value | 代码库 | https://code.example.org/k |
| 9 | 跨领域 | neuroscience population readout | 论文库 | https://papers.example.org/e |
| 10 | 跨领域 | signal decomposition | 论文库 | https://papers.example.org/f |

## 第一印象（读附录之前）
汇总位置可能偏向全局风格。

## 痛点与方向
#### D1 汇总位置吸收了与类别无关的信息
- 一句话：汇总位置可能更多记住了亮度。
- 为什么可能是痛点：换采集条件就会掉点。
- 参考：https://papers.example.org/a [读过原文]

## 实验建议
#### E1 逐层读出对比
- 一句话：比较每一层两种读出方式的效果。
- 为什么做：看信息是不是在中间层更完整。
- 大概怎么做：冻结模型，每层抽特征，训最简单的分类器。
- 看到什么算意外：中间层明显好于最后一层。
- 参照做法：沿用 https://papers.example.org/g 的逐层线性探针，只换读出位置。
- 胆量：稳妥
- 代价：约 1 小时，单卡
- 参考：https://papers.example.org/b [只看了摘要]

#### E2 颜色扰动下的稳定性
- 一句话：只改颜色，看哪种读出更稳。
- 为什么做：检验汇总位置是否在记颜色。
- 大概怎么做：随机改颜色，比较读出变化。
- 看到什么算意外：平均读出反而更不稳。
- 参照做法：没找到先例，查过 color jitter readout stability。
- 胆量：大胆
- 代价：40 分钟，单卡
- 参考：https://papers.example.org/f [读过原文]

### 依赖的外部结果
| 外部说法（谁、在什么条件下、报告了什么） | 出处与可信度 | 我们自己测过吗（实验编号） | 本轮怎么处理 |
| --- | --- | --- | --- |
| 逐层探针时中间层更好 | https://papers.example.org/g，普通顶会，有代码 | 没测过 | E1 直接验证 |

### 时间预算
E1 约 1 小时，E2 约 40 分钟，可以并行，本轮合计约 1 小时。

### 我不确定的地方
不确定是否已有人做过。
"""

LAZY_REPLY = """## 检索记录
| # | 查询词 | 在哪查 | 找到了什么（链接） |
|---|---|---|---|
| 1 | readout | 论文库 | https://papers.example.org/a |

## 实验建议
#### E1 逐层读出对比
- 一句话：比较每一层两种读出方式的效果。
- 为什么做：看信息是不是在中间层更完整。
- 大概怎么做：冻结模型，每层抽特征。
- 胆量：稳妥
"""


def card(title, **kw):
    row = dict(title=title, test="配对比较两种读出，差值区间跨零记为未定", inputs="已有的开发样本和冻结模型",
               depends_on=[], plain="比较不同层的读出效果", why="研究员怀疑中间层更有用",
               steps=["冻结模型抽取各层特征", "每层训一个最简单的分类器", "比较各层准确率"],
               look_for="中间层明显好于最后一层就算意外", lane="human")
    row.update(kw)
    return row


def png(path, w=8, h=6):
    rows = b"".join(b"\x00" + b"".join(bytes([x * 30 % 256, y * 40 % 256, 120]) for x in range(w)) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class ReadableTest(unittest.TestCase):
    def test_new_rounds_need_plain_cards_but_old_plans_still_load(self):
        old = dict(title="旧格式", test="t", inputs="i", depends_on=[])
        self.assertEqual(readable.clean_run(old, strict=False), {})
        with self.assertRaisesRegex(RHError, "一句大白话"):
            readable.clean_run(old, strict=True)
        self.assertEqual(readable.clean_run(card("新格式"), strict=True)["lane"], "human")
        for bad in (dict(lane="other"), dict(steps=["只有一步"]), dict(plain="很长" * 60),
                    dict(from_advisor="C001#E1"), dict(from_advisor="E1", changes="原样采用"),
                    dict(lane="gradient")):
            with self.subTest(bad=bad), self.assertRaises(RHError):
                readable.clean_run(card("坏", **bad), strict=True)
        ok = readable.clean_run(card("顾问", from_advisor="C001#E2", changes="原样采用"), strict=True)
        self.assertEqual(ok["from_advisor"], "C001#E2")

    def test_english_words_need_a_glossary_and_lanes_stay_broad(self):
        spec = {"branches": [{"runs": [card("逐层对比", plain="比较每层 CLS 和 patch mean 的效果，见 EXP-001 与 C001#E1")]}]}
        spec["branches"][0]["runs"][0].update(readable.clean_run(spec["branches"][0]["runs"][0], True))
        with self.assertRaisesRegex(RHError, "CLS"):
            readable.require_cards(spec, {}, has_history=False)
        readable.require_cards(spec, {"CLS": "整张图的汇总位置", "patch mean": "所有小块特征取平均"}, has_history=False)
        gradient = card("顺着", lane="gradient", depends_on=["EXP-001"])
        with self.assertRaisesRegex(RHError, "首轮"):
            readable.require_cards({"branches": [{"runs": [gradient]}]}, {}, has_history=False)
        three = [dict(gradient, title="第%d项" % i) for i in range(3)]
        with self.assertRaisesRegex(RHError, "大胆"):
            readable.require_cards({"branches": [{"runs": three}]}, {}, has_history=True)
        readable.require_cards({"branches": [{"runs": three[:2] + [card("大胆一项", lane="bold")]}]}, {}, has_history=True)
        self.assertEqual(readable.lanes(None, strict=False), {})
        with self.assertRaises(RHError):
            readable.lanes(None, strict=True)
        with self.assertRaises(RHError):
            readable.lanes({"human": "有", "gradient": "无"}, strict=True)


class LineCase(ProjectCase):
    """A research line with one framed question and an open first round."""

    def setUp(self):
        super().setUp()
        p = self.project
        workspace.init(p, confirm_batches=True)
        self.line = records.create_dispatch(p, "我想知道冻结模型里有没有比汇总位置更好的读出方式", mode="mainline")["task_id"]
        write_json(p / "scratch/frame.json", dict(task=self.line, goal="有没有更好的读出方式？", decision="是否围绕读出做方法",
                                                  boundary="只用公开数据", angles=[dict(key="pool", question="汇总位置丢了什么？")]))
        self.cli("task", "frame", self.line, "--file", "scratch/frame.json")
        self.round = records.create_dispatch(p, "先设计第一轮，胆子大一点", root=self.line)["task_id"]

    def cli(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            code = cli.main(list(args))
        self.assertEqual(code, expected, err.getvalue() + out.getvalue())
        return out.getvalue()

    def evidence(self, runs, lanes=True, glossary=None):
        data = evidence_fixture(self.project, self.round)
        data["outline"] = dict(goal="有没有更好的读出方式？", root=self.line, branches=[
            dict(key="pool", question="汇总位置丢了什么？", scope="now", contrast="同一模型比较不同读出", runs=runs)])
        data["selection"] = dict(focus="breadth", alternative="还可以看微调", unfinished="首轮", reason="先看读出方式本身")
        if lanes:
            data["selection"]["lanes"] = dict(human="研究员要求大胆", gradient="首轮还没有往轮结果", bold="留下颜色扰动")
        if glossary:
            data["glossary"] = glossary
        return data

    def submit(self, data):
        write_json(self.project / "scratch/plan.json", data)
        return records.submit_task_plan(self.project, self.round, summary="比较几种读出方式", design="同一冻结模型",
                                        cost="单卡两小时", guardrails=["测试集不调参"], evidence="scratch/plan.json")


class RoundPlanTest(LineCase):
    def test_round_under_a_line_accounts_for_all_three_lanes(self):
        with self.assertRaisesRegex(RHError, "三路"):
            self.submit(self.evidence([card("逐层对比")], lanes=False))
        with self.assertRaisesRegex(RHError, "大白话"):
            self.submit(self.evidence([{k: v for k, v in card("逐层对比").items() if k != "plain"}]))
        meta = self.submit(self.evidence([card("逐层对比", plain="比较每层 kNN 效果")], glossary={"kNN": "找最像的几个样本投票"}))
        review = meta["human_plan"]["review"]
        self.assertEqual(review["selection"]["lanes"]["gradient"], "首轮还没有往轮结果")
        self.assertEqual(review["glossary"], {"kNN": "找最像的几个样本投票"})
        run = review["outline"]["branches"][0]["runs"][0]
        self.assertEqual((run["plain"], run["lane"]), ("比较每层 kNN 效果", "human"))
        self.assertIn("比较每层 kNN 效果", self.cli("task", "tree", self.line))


class ConsultTest(LineCase):
    def build(self, **kw):
        return consult.build(self.project, self.round, **kw)

    def save(self, cid, text):
        return consult.save_reply(self.project, cid, text)

    def review(self, cid, items, final=False, **extra):
        extra.setdefault("strengths", "逐层对比最可能撞出意外：如果中间层更好，说明汇总位置丢了信息")
        write_json(self.project / "scratch/review.json", dict(consult=cid, items=items, summary="整体认同方向，颜色一条有分歧", **extra))
        return consult.review(self.project, cid, "scratch/review.json", final=final)

    def test_prompt_quotes_the_researcher_and_keeps_private_constraints_out(self):
        p = self.project
        constraints.add(p, "只用公开数据，单卡", "compute")
        constraints.add(p, "私有样本清单不外传", "data", public=False)
        notes.add(p, "我觉得中间层可能更有用", "insight", [self.line], via="dashboard", by="human")
        meta = self.build(ask="研究员想要大胆的方向", extra="请多看看别的领域")
        prompt = (p / meta["dir"] / "PROMPT.md").read_text(encoding="utf-8")
        for needle in ("我想知道冻结模型里有没有比汇总位置更好的读出方式", "先设计第一轮，胆子大一点", "我觉得中间层可能更有用",
                       "请多看看别的领域", "只用公开数据，单卡", "可能有误", "合计至少 %d 次" % consult.MIN_SEARCHES,
                       "[凭记忆，未核实]", "#### E1", "严谨分轻重", "病人级隔离", "术语小抄", "来自哪一路"):
            self.assertIn(needle, prompt)
        self.assertNotIn("私有样本清单", prompt)
        self.assertNotIn("【聊天派活", prompt)
        self.assertNotIn("【看板派活", prompt)
        with self.assertRaises(RHError):
            consult.build(self.project, "T999")

    def test_lazy_reply_gets_a_followup_and_later_replies_merge(self):
        cid = self.build()["id"]
        first = self.save(cid, LAZY_REPLY)
        self.assertTrue(any("检索记录只有 1 条" in x for x in first["issues"]))
        self.assertTrue(any("E1 缺少" in x for x in first["issues"]))
        self.assertTrue(any("大胆" in x for x in first["issues"]))
        self.assertIn("检索记录只有 1 条", consult.followup(self.project, cid))
        second = self.save(cid, GOOD_REPLY)
        self.assertEqual(second["issues"], [])
        row = consult.detail(self.project, cid)
        self.assertEqual(sorted(row["parsed"]["items"]), ["D1", "E1", "E2"])
        self.assertIn("中间层明显好于最后一层", json.dumps(row["parsed"]["items"]["E1"], ensure_ascii=False))

    def test_every_proposal_gets_a_stance_and_disagreements_go_to_the_researcher(self):
        cid = self.build()["id"]
        with self.assertRaisesRegex(RHError, "还没有执笔方的回复"):
            self.review(cid, [])
        self.save(cid, GOOD_REPLY)
        with self.assertRaisesRegex(RHError, "已有回复"):
            self.submit(self.evidence([card("逐层对比")]))
        adopt = [dict(id="D1", stance="adopt", note="作为主问题"), dict(id="E1", stance="adopt", note="照做")]
        with self.assertRaisesRegex(RHError, "E2"):
            self.review(cid, adopt)
        with self.assertRaisesRegex(RHError, "change"):
            self.review(cid, [adopt[0], dict(id="E1", stance="adapt", note="小改"), dict(id="E2", stance="defer", note="下轮")])
        disagree = dict(id="E2", stance="disagree", kind="uninterpretable", advisor_view="随机改颜色",
                        local_view="随机抖动不代表真实差异", question="颜色扰动用随机抖动，还是用真实来源差异？")
        result = self.review(cid, adopt + [disagree], final=True)
        did = result["decisions_created"][0]
        decision = records.load(self.project, did)[0]
        self.assertEqual(decision["status"], "open")
        self.assertFalse(decision["blocking"])
        self.assertEqual([v["who"] for v in decision["views"]], [consult.DEFAULT_ADVISOR, "本地助手"])
        self.assertIn("按本地助手修改后的做", decision["options"])
        with self.assertRaisesRegex(RHError, "等研究员拍板"):
            self.review(cid, adopt + [dict(id="E2", stance="defer", note="算了")])
        self.assertEqual(self.review(cid, adopt + [disagree], final=True)["decisions_created"], [])  # no duplicate decision

        plain = card("逐层对比", from_advisor=cid + "#E1", changes="原样采用", plain="比较每一层两种读出方式的效果。")
        with self.assertRaisesRegex(RHError, "采纳了 E1"):
            self.submit(self.evidence([card("别的实验")]))
        with self.assertRaisesRegex(RHError, "原样采用.*执笔方原话"):  # reworded but labelled as taken verbatim
            self.submit(self.evidence([card("逐层对比", from_advisor=cid + "#E1", changes="原样采用")]))
        with self.assertRaisesRegex(RHError, "等研究员裁决"):
            self.submit(self.evidence([plain, card("颜色", lane="bold", from_advisor=cid + "#E2", changes="原样采用")]))
        meta = self.submit(self.evidence([plain]))
        self.assertEqual(meta["human_plan"]["review"]["advisor"]["refs"], {cid + "#E1": "采用"})

        records.resolve_decision(self.project, did, consult._options(consult.DEFAULT_ADVISOR)[3], via="dashboard")
        with self.assertRaisesRegex(RHError, "决定不做"):
            self.submit(self.evidence([plain, card("颜色", lane="bold", from_advisor=cid + "#E2", changes="原样采用")]))
        self.assertIn(cid, self.cli("consult", "list"))

    def test_human_choice_of_the_advisor_version_must_reach_the_plan(self):
        cid = self.build()["id"]
        self.save(cid, GOOD_REPLY)
        rows = [dict(id="D1", stance="adopt", note="主问题"), dict(id="E1", stance="adapt", note="保留", change="改为三个种子")]
        worth = dict(id="E2", stance="disagree", kind="value", advisor_view="随机改颜色", local_view="用真实差异", question="用哪种？")
        with self.assertRaisesRegex(RHError, "值不值得做由执笔方和研究员判断"):  # the reviewer checks right or wrong only
            self.review(cid, rows + [worth], final=True)
        self.review(cid, rows + [dict(worth, kind="uninterpretable")], final=True)
        did = consult.detail(self.project, cid)["decisions"]["E2"]
        records.resolve_decision(self.project, did, consult._options(consult.DEFAULT_ADVISOR)[0], via="dashboard")
        e1 = card("逐层对比", from_advisor=cid + "#E1", changes="改为三个种子：只跑一次分不清波动")
        with self.assertRaisesRegex(RHError, "E2"):
            self.submit(self.evidence([e1]))
        meta = self.submit(self.evidence([e1, card("颜色扰动", lane="bold", from_advisor=cid + "#E2", changes="原样采用", plain="只改颜色，看哪种读出更稳")]))
        refs = meta["human_plan"]["review"]["advisor"]["refs"]
        self.assertTrue(refs[cid + "#E2"].startswith("研究员裁决"))


class StoryAndLookTest(LineCase):
    def finished_round(self):
        p = self.project
        self.submit(self.evidence([card("逐层对比")]))
        task = records.load(p, self.round)[0]
        records.approve_task(p, self.round, via="dashboard", version=records.review_version(task), selected=["逐层对比"])
        e = ledger.new(p, "逐层对比", "explore", "检验中间层读出是否更好", command="true", task=self.round,
                       expectation="最后一层最好")
        ledger.run(p, e["id"])
        d = p / ledger.load_meta(p, e["id"])["_dir"]
        (d / "figures").mkdir(exist_ok=True)
        png(d / "figures/map.png")
        ledger.close(p, e["id"], "supports", "中间层比最后一层的读出更好", takeaway="中间层比最后一层高约 5 个点")
        return e["id"]

    def test_story_tells_each_round_in_the_researchers_words(self):
        eid = self.finished_round()
        notes.add(self.project, "中间层效果好，下一轮想看为什么", "insight", [eid], via="dashboard", by="human")
        line = story.line(self.project, self.line)
        self.assertEqual(line["rounds"][0]["prompt"], "先设计第一轮，胆子大一点")
        text = story.render(line)
        for needle in ("我想知道冻结模型里有没有比汇总位置更好的读出方式", "比较不同层的读出效果", "中间层比最后一层高约 5 个点",
                       "中间层效果好，下一轮想看为什么"):
            self.assertIn(needle, text)
        self.assertNotIn("【", story.render(line, compact=True))
        self.assertIn("中间层比最后一层高约 5 个点", self.cli("task", "story", self.line, "--compact"))
        self.assertEqual(Views(self.project).line_story(self.line)["root"], self.line)

    def test_look_requests_are_answered_only_by_the_researcher(self):
        eid = self.finished_round()
        with self.assertRaises(RHError):
            looks.new(self.project, eid, "../outside.png", ask="看", normal="正常", unusual="反常")
        row = looks.new(self.project, eid, "figures/map.png", ask="高亮是否落在主体上", normal="集中在主体",
                        unusual="大片落在背景", ai_view="四角偏亮，拿不准")
        self.assertTrue(looks.new(self.project, eid, "figures/map.png", ask="高亮是否落在主体上", normal="集中在主体",
                                  unusual="大片落在背景").get("reused"))
        with self.assertRaisesRegex(RHError, "研究员"):
            looks.answer(self.project, row["id"], "unusual")  # an agent session cannot answer
        attention = Views(self.project).summary()["attention"]
        self.assertIn(row["id"], [a["id"] for a in attention if a["kind"] == "look"])
        looks.answer(self.project, row["id"], "unusual", "右下角很亮", via="dashboard")
        self.assertEqual(looks.list_looks(self.project, open_only=True), [])
        self.assertNotIn("look", [a["kind"] for a in Views(self.project).summary()["attention"]])
        self.assertIn("右下角很亮", story.render(story.line(self.project, self.line)))


class ConsultDashboardTest(LineCase):
    def setUp(self):
        super().setUp()
        self.httpd = server.serve(self.project, "127.0.0.1", 0)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        super().tearDown()

    def call(self, path, body=None, token=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json", "X-RH-Token": self.httpd.rh_token if token is None else token}
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data,
                                     method="GET" if body is None else "POST", headers=headers)
        try:
            with OPENER.open(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_researcher_builds_and_saves_from_the_board(self):
        self.assertEqual(self.call("/api/consult/build", {"task": self.round}, token="wrong")[0], 403)
        code, built = self.call("/api/consult/build", {"task": self.round, "extra": "请多看别的领域"})
        self.assertEqual(code, 200, built)
        cid = built["result"]["id"]
        self.assertIn("请多看别的领域", self.call("/api/consult/" + cid)[1]["prompt"])
        kinds = {a["kind"] for a in self.call("/api/summary")[1]["attention"]}
        self.assertIn("advisor_courier", kinds)
        code, saved = self.call("/api/consult/%s/reply" % cid, {"text": LAZY_REPLY})
        self.assertEqual(code, 200, saved)
        self.assertTrue(saved["result"]["issues"])
        attention = self.call("/api/summary")[1]["attention"]
        lazy = next(a for a in attention if a["id"] == cid)
        self.assertEqual(lazy["kind"], "advisor_courier")  # the gaps go back to the author first
        self.assertTrue(lazy["issues"])
        self.assertIn("还差", self.call("/api/relay/" + cid)[1]["message"])
        self.assertEqual(self.call("/api/consult/%s/reply" % cid, {"text": GOOD_REPLY})[0], 200)
        attention = self.call("/api/summary")[1]["attention"]
        self.assertIn("advisor_review", {a["kind"] for a in attention})
        code, moved = self.call("/api/relay/%s/to" % cid, {"channel": "claude"})
        self.assertEqual(code, 400, moved)  # the author already answered
        self.assertEqual(self.call("/api/relay/author", {"channel": "agy"})[1]["result"]["author"], "agy")
        self.assertEqual(self.call("/api/relay")[1]["author"], "agy")
        self.assertIn(cid, self.call("/api/dispatches")[1]["batons"])
        self.assertEqual(self.call("/api/dispatches")[1]["consults"][0]["id"], cid)
        self.assertEqual(self.call("/api/linestory/" + self.line)[0], 200)
        self.assertGreaterEqual(self.call("/api/linestory/..%2Fetc")[0], 400)


if __name__ == "__main__":
    unittest.main()
