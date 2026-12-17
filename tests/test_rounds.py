import contextlib
import io
import json
import os
import sys
import unittest

from lab import lines, rounds, runs
from lab.core import LabError, read_text, require_human
from tests._util import PLAN, ProjectCase

RESULTS = """---
round: R001
author: codex
---
# R001 结果（只记事实）

## E1 · 按目标大小分组看结果
- **状态**：完成
- **主要数字**：小 0.41，中 0.70，大 0.83
- **对照跑前预期**：预期低 5–10 个点；实际低 29 个点

## E2 · 看看标注
- **状态**：完成
- **主要数字**：50 张里 21 张漏标
"""

OBS = """---
round: R001
author: gemini
---
# R001 看到了什么

## O1 · 小目标比预期差得多
- **看到了什么**：小目标 Dice 0.41，比大目标低 42 个点
- **为什么不寻常**：预期只低 5–10 个点
- **可能的解释**：标注漏标；分辨率不够；评测按面积分组有偏
- **最便宜的验证**：只在标注完整的子集上重算
- **如果是真的**：可能是标注问题而不是模型问题
- **把握**：中
- **涉及**：E1、E2

## O2 · 漏标集中在边缘
- **看到了什么**：21 张漏标里 17 张在图像边缘
- **为什么不寻常**：标注员通常不会系统性漏掉边缘
- **可能的解释**：裁剪流程；标注工具
- **最便宜的验证**：查原始全图
- **把握**：低
- **涉及**：E2
"""

OLD_REPLY = """# R001 对核对的回应

## O1
- **判断**：无异议
- **回应**：数字都对上了
- **现在的说法**：小目标比预期差很多，可能部分来自漏标
- **现在的把握**：中

## O2
- **判断**：我错了
- **回应**：是 15 张不是 17 张，仍然集中在边缘
- **现在的说法**：漏标多在边缘（15/21）
- **现在的把握**：低

## 给研究员的话
先看 O1。
"""

REPLY = OLD_REPLY.replace("## O2", "### 最终完整表述\n小目标 Dice 低于预期，漏标影响仍待验证。\n\n## O2").replace(
    "## 给研究员的话", "### 最终完整表述\n21 张漏标中的 15 张在边缘，原因待核实。\n\n## 给研究员的话")

CHECK = """# R001 核对

## O1
- **数字**：✓ 与 per_group.csv 一致
- **可能是 bug**：没发现
- **说法**：可以

## O2
- **数字**：✗ 是 15 张，不是 17 张
- **可能是 bug**：无
- **说法**：可以
"""


class ReportTest(ProjectCase):
    def test_figure_formats_and_pages(self):
        for sep in ("—", "--", "：", ":", "-"):
            with self.subTest(sep=sep):
                self.assertEqual(rounds._parse_figures("- [分割图](charts/e.pdf#page=4) %s 看横轴" % sep),
                                 [dict(title="分割图", path="charts/e.pdf", page=4, caption="看横轴")])
        self.assertEqual(rounds._parse_figures(
            "正文 [图](a.png)\n- [样本](runs/a.png)\n- [无效](b.pdf#page=0)\n- [无效](b.pdf#page=-1)"),
            [dict(title="样本", path="runs/a.png", page=None, caption="")])

    def test_structured_results_and_facts(self):
        rid = rounds.new_round(self.p, "看分组")
        self.write("research/rounds/R001/plan.md", PLAN)
        self.write("research/rounds/R001/check.md", CHECK)
        tables = "|组|值|\n|---|---:|\n|甲|1|\n\n|组|值|\n|---|---:|\n|乙|2|"
        text = """## E1 · 一项
- **状态**：完成
- **一句话摘要（可选）**：两组
- **和方案不一样的地方**：无
- **对照跑前预期**：相符
### 核心结果
%s
### 精选图表与实拍样例
- [样本](runs/a.png) — 左右对照
### 工程与复现细节
- **状态**：仅用于说明
- **分组表**：scores.csv
### 评论
不应带入
""" % tables
        res = rounds.parse_results(text)
        x = res["E1"]
        self.assertEqual((x["summary"], x["diff"], x["expect"]), ("两组", "无", "相符"))
        self.assertEqual(x["core_md"], tables)
        self.assertEqual(x["figures"][0]["caption"], "左右对照")
        self.assertEqual(x["details_md"], "- **状态**：仅用于说明\n- **分组表**：scores.csv")
        self.assertEqual(x["state"], "完成")
        self.assertTrue(x["final"])
        self.assertIn("### 评论", x["text"])
        facts = rounds.facts(self.p, rid, res)
        self.assertIn(tables, facts)
        self.assertIn("scores.csv", facts)
        self.assertNotIn("不应带入", facts)
        self.assertNotIn("per_group.csv", facts)
        self.assertNotIn("仅用于说明", facts)
        alt = text.replace("核心结果", "主要数字").replace("图表与实拍样例", "图表").replace("工程与复现细节", "细节与复现")
        for k in ("core_md", "figures", "details_md"):
            self.assertEqual(rounds.parse_results(alt)["E1"][k], x[k])
        old = rounds.parse_results(RESULTS)["E1"]
        self.assertIn("0.41", old["fields"]["主要数字"])
        self.assertEqual((old["core_md"], old["figures"], old["details_md"]), ("", [], ""))
        self.assertEqual(rounds._subsections(old["text"]), (old["text"], {}))

    def test_reply_subsections_do_not_override_judgment_or_lint(self):
        obs, checks = rounds.parse_observations(OBS), rounds.parse_check(CHECK)
        old = rounds.parse_reply(OLD_REPLY)
        self.assertEqual(rounds.lint_reply(obs, checks, old), [])
        item = old["items"]["O1"]
        self.assertEqual((item["title"], item["final_md"], item["figures"]), ("", "", []))
        body = "- **判断**：我错了\n- **回应**：正文条目\n\n|甲|乙|\n|---|---|\n|1|2|"
        for title, gallery in (("最终完整表述", "关键证据图"), ("完整表述", "证据图")):
            text = OLD_REPLY.replace("## O1\n", "## O1 · 修订标题\n").replace(
                "## O2", "- **下一步**：核对\n### %s\n%s\n### %s\n- [曲线](charts/e.pdf#page=4) — 图注\n## O2"
                % (title, body, gallery))
            reply = rounds.parse_reply(text)
            x = reply["items"]["O1"]
            self.assertEqual((x["title"], x["next"], x["final_md"]), ("修订标题", "核对", body))
            self.assertEqual(x["figures"][0]["page"], 4)
            self.assertNotIn("正文条目", x["header"])
            for key in ("judgment", "kind", "reply", "now", "sure"):
                self.assertEqual(x[key], item[key])
            self.assertEqual(rounds.lint_reply(obs, checks, reply), [])
            missing = rounds.parse_reply(text.replace("- **回应**：数字都对上了", ""))
            self.assertTrue(rounds.lint_reply(obs, checks, missing))


class FlowTest(ProjectCase):
    def test_full_round(self):
        p = self.p
        rid = rounds.new_round(p, "我想看看小目标是不是特别差")
        self.assertEqual(rid, "R001")
        self.assertIn("小目标", read_text(p.round_dir(rid) / "ask.md"))
        self.assertEqual(rounds.stage(p, rid)["who"], "gemini")

        self.write("research/rounds/R001/plan.md", PLAN)
        plan = rounds.parse_plan(PLAN)
        self.assertEqual([c["id"] for c in plan["cards"]], ["E1", "E2"])
        self.assertIn("【改动】", plan["cards"][0]["fields"]["怎么做"])
        lint = rounds.lint_plan(p, rid)
        self.assertTrue(lint["ok"], lint)
        self.assertAlmostEqual(lint["hours"], 3.3, places=1)
        st = rounds.stage(p, rid)
        self.assertEqual(st["who"], "codex")
        self.assertIn("lab-review", st["say"])

        # a suggestion still gets one reply from Gemini; plain limitations go straight to the researcher
        self.write("research/rounds/R001/review.md", "# 审稿\n\n## 值得做的地方\n- 抓得准\n\n## 意见\n### R1 [建议] 存逐样本\n- 依据：方便分析\n")
        self.assertEqual(rounds.stage(p, rid)["code"], "respond")
        self.assertTrue(rounds.stage(p, rid)["deep"])
        self.write("research/rounds/R001/review.md", "# 审稿\n\n## 值得做的地方\n- 抓得准\n\n## 意见\n### R1 [局限] 没有病人编号\n- 依据：公开数据\n")
        self.assertEqual(rounds.stage(p, rid)["code"], "approve")

        rounds.decide(p, rid, {"E1": ("approved", ""), "E2": ("hold", "")}, via="test")
        self.assertEqual(rounds.approved(p, rid), ["E1"])
        self.assertEqual(rounds.stage(p, rid)["code"], "run")

        with self.assertRaises(LabError):
            runs.preflight(p, rid, "E2")  # not approved
        res = runs.start(p, rid, "E1", [sys.executable, "-c", "import os;open(os.environ['LAB_RUN_DIR']+'/x.txt','w').write('1')"],
                         data="数据集A", name="smoke")
        self.assertEqual(res["meta"]["exit_code"], 0)
        self.assertTrue((res["dir"] / "x.txt").is_file())
        self.assertFalse(res["meta"].get("data_warning"))
        bad = runs.start(p, rid, "E1", [sys.executable, "-c", "pass"], data="数据集Z")
        self.assertIn("数据集Z", bad["meta"]["data_warning"])

        self.write("research/rounds/R001/results.md", RESULTS)
        self.assertEqual(rounds.stage(p, rid)["code"], "observe")
        self.write("research/rounds/R001/observations.md", OBS)
        self.assertEqual(rounds.stage(p, rid)["code"], "check")
        self.write("research/rounds/R001/check.md", CHECK)
        chk = rounds.parse_check(CHECK)
        self.assertEqual(chk["O1"]["mark"], "✓")
        self.assertEqual(chk["O2"]["mark"], "✗")
        self.assertEqual(rounds.stage(p, rid)["code"], "reply")
        self.write("research/rounds/R001/reply.md", REPLY)
        st = rounds.stage(p, rid)
        self.assertEqual(st["code"], "curate")

        lines.keep(p, rid, "O1", "star", "这可能是标注问题，值得追", via="test")
        lines.keep(p, rid, "O2", "drop", via="test")
        md = read_text(p.lines_md)
        self.assertIn("这可能是标注问题", md)
        self.assertIn("先独立构思", md)
        self.assertNotIn("漏标集中在边缘", md)  # dropped leads are never shown
        st = rounds.stage(p, rid)
        self.assertEqual(st["code"], "done")
        self.assertIn("E2", st["label"])  # the held experiment is mentioned, not forgotten

    def test_lint_blocks_missing_expectation(self):
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN.replace("- **正常应该看到**：九成以上标注完整\n", ""))
        lint = rounds.lint_plan(p, rid)
        self.assertIn("缺「正常应该看到」", lint["cards"]["E2"])
        with self.assertRaises(LabError):
            rounds.decide(p, rid, {"E2": ("approved", "")}, via="test")

    def test_dataset_verdict_conflict_is_flagged(self):
        from lab import data
        p = self.p
        data.new_note(p, "数据集A")
        data.set_verdict(p, data.slug_of("数据集A"), "分割", False, "掩膜不全", via="test")
        rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        lint = rounds.lint_plan(p, "R001")
        self.assertTrue(any("之前判断过不适合" in w for w in lint["warnings"]), lint)
        self.write("research/rounds/R001/plan.md", PLAN.replace("- **局限**：没有病人编号", "- **局限**：【特殊情况】就是要看不全的掩膜；没有病人编号"))
        lint = rounds.lint_plan(p, "R001")
        self.assertFalse(any("之前判断过不适合" in w for w in lint["warnings"]))

    def test_editing_an_approved_card_voids_the_approval(self):
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        rounds.decide(p, rid, {"E1": ("approved", ""), "E2": ("approved", "")}, via="test")
        self.assertEqual(rounds.approved(p, rid), ["E1", "E2"])
        # whitespace-only edits don't matter; a changed dataset does
        self.write("research/rounds/R001/plan.md", PLAN.replace("- **数据**：数据集A\n", "- **数据**：数据集A \n"))
        self.assertEqual(rounds.approved(p, rid), ["E1", "E2"])
        self.write("research/rounds/R001/plan.md", PLAN.replace("- **数据**：数据集A\n", "- **数据**：数据集B\n"))
        self.assertEqual(rounds.approved(p, rid), ["E1"])
        self.assertTrue(rounds.decisions(p, rid)["E2"]["changed"])
        with self.assertRaises(LabError) as cm:
            runs.preflight(p, rid, "E2")
        self.assertIn("改过", str(cm.exception))

    def test_review_lint(self):
        p = self.p
        many = "# 审稿\n\n## 值得做的地方\n- 好\n\n## 意见\n" + "".join(
            "### R%d [事实错误] 问题%d\n- 依据：ls\n" % (i, i) for i in range(1, 5))
        self.assertTrue(any("最多 3 条" in m for m in rounds.lint_review(p, many)))
        no_strength = "# 审稿\n\n## 意见\n### R1 [跑不通] 显存\n- 建议：减小\n"
        msgs = rounds.lint_review(p, no_strength)
        self.assertTrue(any("值得做的地方" in m for m in msgs))
        self.assertTrue(any("依据" in m for m in msgs))
        odd = "# 审稿\n\n## 值得做的地方\n- 好\n\n## 意见\n### R1 [病人隔离] 必须做\n- 依据：严谨\n"
        self.assertTrue(any("不在允许范围" in m for m in rounds.lint_review(p, odd)))

    def test_respond_stage_and_two_round_limit(self):
        p = self.p
        rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        self.write("research/rounds/R001/review.md", "# 审稿\n\n## 值得做的地方\n- 好\n\n## 意见\n### R1 [事实错误] 没有 test\n- 依据：ls\n")
        self.assertEqual(rounds.stage(p, "R001")["code"], "respond")
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 2"))
        self.assertEqual(rounds.stage(p, "R001")["code"], "respond")  # version alone is not a response
        self.write("research/rounds/R001/plan.md", PLAN.replace("version: 1", "version: 3"))
        self.assertTrue(any("两轮" in w for w in rounds.lint_plan(p, "R001")["warnings"]))

    def test_directions_wait_for_pick(self):
        p = self.p
        rounds.new_round(p, "我也不知道做什么，大概和不确定性有关")
        self.write("research/rounds/R001/directions.md", "# 方向\n\n## D1 · 校准\n## D2 · 拒识\n")
        self.assertEqual(rounds.stage(p, "R001")["code"], "pick")
        self.write("research/rounds/R001/choice.json", json.dumps({"pick": "D2"}))
        st = rounds.stage(p, "R001")
        self.assertEqual(st["who"], "gemini")
        self.assertIn("D2", st["say"])

    def test_trash_experiment_hides_everything_derived(self):
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        rounds.decide(p, rid, {"E1": ("approved", ""), "E2": ("approved", "")}, via="test")
        self.write("research/rounds/R001/results.md", RESULTS)
        self.write("research/rounds/R001/observations.md", OBS)
        self.write("research/rounds/R001/check.md", CHECK)
        lines.keep(p, rid, "O1", "star", via="test")
        lines.keep(p, rid, "O2", "star", via="test")
        rounds.trash_exp(p, rid, "E2", "标注抽样方法错了")
        res = read_text(p.round_dir(rid) / "results.md")
        self.assertNotIn("21 张漏标", res)
        self.assertIn("回收站", res)
        obs = read_text(p.round_dir(rid) / "observations.md")
        self.assertNotIn("漏标集中在边缘", obs)       # only-E2 observation moved out
        self.assertIn("小目标比预期差得多", obs)        # mixed E1+E2 observation stays
        self.assertNotIn("15 张", read_text(p.round_dir(rid) / "check.md"))
        self.assertIn("21 张漏标", read_text(p.trash / "R001-E2.md"))
        vis = {r["obs"]: r for r in lines.visible(p)}
        self.assertNotIn("O2", vis)
        self.assertIn("证据可能不完整", vis["O1"].get("note", ""))
        with self.assertRaises(LabError):
            runs.preflight(p, rid, "E2")

    def test_trash_and_restore_round(self):
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        self.write("research/rounds/R001/observations.md", OBS)
        lines.keep(p, rid, "O1", "star", via="test")
        rounds.trash_round(p, rid, "方向错了")
        self.assertEqual(rounds.list_rounds(p), [])
        self.assertEqual(lines.visible(p), [])
        self.assertEqual(rounds.next_round_id(p), "R002")  # binned ids are not reused
        rounds.restore_round(p, rid)
        self.assertEqual(len(lines.visible(p)), 1)

    def test_missed_clues_and_promoted_observation_curation(self):
        from lab import board
        p = self.p
        rid = rounds.new_round(p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        self.write("research/rounds/R001/observations.md", OBS)
        self.write("research/rounds/R001/check.md", CHECK + "\n## 可能漏掉的线索\n### M1 · 灰度崩溃\n- **数据**：3.56%\n")
        promoted_reply = REPLY + (
            "\n## O3 · 采纳升格的新发现\n"
            "- **判断**：无异议\n- **回应**：采纳 M1\n- **现在的说法**：灰度下崩溃\n- **现在的把握**：高\n- **涉及**：E1\n\n"
            "### 最终完整表述\n完整说明。\n\n"
            "## 对 Codex 补充候选的取舍\n| 候选 | 取舍 | 理由 |\n|---|---|---|\n| M1 | 采纳升格 | 很有价值 |\n"
        )
        self.write("research/rounds/R001/reply.md", promoted_reply)
        detail = board.round_detail(p, rid)
        self.assertIn("灰度崩溃", detail["check_missed"])
        self.assertIn("采纳升格", detail["reply"]["missed"])
        self.assertEqual(detail["reply"]["items"]["O3"]["exps"], ["E1"])
        row = lines.keep(p, rid, "O3", "star", "很反常", via="test")
        self.assertEqual(row["title"], "采纳升格的新发现")
        self.assertEqual(row["exps"], ["E1"])


class HumanOnlyTest(ProjectCase):
    def test_agents_are_refused(self):
        os.environ["LAB_AGENT"] = "codex"
        with self.assertRaises(LabError):
            require_human("批准", assume_yes=True)

    def test_no_terminal_is_refused(self):
        # unittest runs without a terminal on stdin in CI; simulate explicitly
        class NoTTY:
            def isatty(self):
                return False
        old = sys.stdin
        sys.stdin = NoTTY()
        try:
            with self.assertRaises(LabError):
                require_human("批准", assume_yes=True)
        finally:
            sys.stdin = old

    def test_cli_approve_refused_for_agent(self):
        from lab.cli import main
        rounds.new_round(self.p, "试试")
        self.write("research/rounds/R001/plan.md", PLAN)
        os.environ["LAB_AGENT"] = "codex"
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["approve", "R1", "E1", "-y"]), 2)
        self.assertEqual(rounds.approved(self.p, "R001"), [])


if __name__ == "__main__":
    unittest.main()
