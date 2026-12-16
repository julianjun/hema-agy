"""Research funnel: constraints → findings (human curation) → pains (four criteria) → method; playbook and packs."""
import json
import os
from pathlib import Path
from unittest import mock

from tests._util import ROOT, ProjectCase

from rh import constraints, findings, gates, inquiry, ledger, playbook, records, status
from rh.util import RHError, read_json, write_doc, write_json


class ConstraintTest(ProjectCase):
    def test_add_retire_and_injection(self):
        c1 = constraints.add(self.project, "课题必须围绕某类细胞图像", "topic", source="导师")
        c2 = constraints.add(self.project, "原始数据只在本机使用", "data", public=False)
        self.assertEqual((c1["id"], c1["by"]), ("C1", "ai"))
        self.assertEqual(constraints.add(self.project, "课题必须围绕某类细胞图像", "topic")["id"], "C1")
        text = (self.project / "research/CONSTRAINTS.md").read_text(encoding="utf-8")
        self.assertIn("C1", text)
        self.assertIn("仅本地", text)
        self.assertEqual(len(constraints.brief(self.project, public_only=True)), 1)
        self.assertIn("C1 课题必须围绕", inquiry.handoff(self.project, "codex", "只读复核", []))
        with self.assertRaises(RHError):  # an agent cannot lift a constraint
            constraints.retire(self.project, "C1", "不需要了")
        constraints.retire(self.project, c2["id"], "研究员确认", via="dashboard")
        self.assertEqual([c["id"] for c in constraints.active(self.project)], ["C1"])
        with self.assertRaises(RHError):
            constraints.add(self.project, "x", "topic")


class FindingPainTest(ProjectCase):
    def _exp(self, expect="预计跨中心掉 3 个点以内"):
        e = ledger.new(self.project, "探索", "explore", "看外部来源差异对表征的影响", command="true",
                       expectation=expect, lens="lens.site-signature")
        ledger.run(self.project, e["id"])
        return e["id"]

    def test_explore_requires_expectation_and_finding_inherits_it(self):
        with self.assertRaises(RHError):
            ledger.new(self.project, "探索", "explore", "看外部来源差异对表征的影响", command="true")
        eid = self._exp()
        fid = findings.new_finding(self.project, "跨中心准确率掉了 18 个点", {"exps": [eid], "observed": "0.91→0.73"})
        meta, _, _ = records.load(self.project, fid)
        self.assertEqual(meta["expected"], "预计跨中心掉 3 个点以内")
        self.assertEqual(records.kind_of(fid), "finding")

    def test_findings_never_carry_next_steps(self):
        with self.assertRaises(RHError):
            findings.new_finding(self.project, "某个类别召回很低", {"next": "下一步做 X"})
        fid = findings.new_finding(self.project, "某个类别召回很低", {})
        with self.assertRaises(RHError):
            records.update(self.project, fid, fields={"next": "做 X"})
        body = records.load(self.project, fid)[1]
        self.assertNotIn("下一步（", body)

    def test_curation_is_human_only_and_drives_focus(self):
        f1 = findings.new_finding(self.project, "跨中心准确率掉了 18 个点", {"salience": "high"})
        f2 = findings.new_finding(self.project, "某个小类别的召回很低", {"salience": "low"})
        f3 = findings.new_finding(self.project, "训练损失前期有平台期", {})
        with self.assertRaises(RHError):
            findings.curate(self.project, f1, "star")  # agent session, CLI path
        findings.curate(self.project, f1, "star", via="dashboard")
        findings.curate(self.project, f1, "note", "这个很关键", via="dashboard")
        findings.curate(self.project, f3, "dismiss", via="dashboard")
        b = findings.board(self.project)
        self.assertEqual([r["id"] for r in b["findings"]], [f1])
        self.assertEqual([r["id"] for r in b["folded"]], [f2])
        self.assertEqual([r["id"] for r in b["dismissed"]], [f3])
        focus = (self.project / "research/HUMAN_FOCUS.md").read_text(encoding="utf-8")
        self.assertIn("这个很关键", focus)
        self.assertIn(f3, focus.split("## 🗑")[1])
        with self.assertRaises(RHError):  # AI may not re-propose what the human dismissed
            findings.new_finding(self.project, "训练损失前期有平台期！", {})
        findings.new_finding(self.project, "训练损失前期有平台期！", {}, despite=f3)
        findings.curate(self.project, f3, "restore", via="dashboard")
        self.assertIn(f3, [r["id"] for r in findings.board(self.project)["findings"]])
        log = (self.project / ".research/curation.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(log), 4)

    def test_pain_criteria_gate_and_human_verdict(self):
        eid, eid2 = self._exp(), self._exp()
        fid = findings.new_finding(self.project, "跨中心准确率掉了 18 个点", {"exps": [eid]})
        pid = findings.curate(self.project, fid, "promote", via="dashboard")["text"]
        self.assertEqual(records.kind_of(pid), "pain")
        rep = gates.gate_pain(self.project, pid)
        self.assertFalse(rep.passed)
        records.update(self.project, pid, fields={"replicated": "第二个 baseline 同样掉 15 个点",
                                                  "scenario": "换机构直接部署", "magnitude": "准确率掉 18 个点",
                                                  "abstraction": "表征中混入与标签无关的来源信号"})
        findings.add_item(self.project, pid, "harm_sources", {"ref": "某权威指南", "says": "要求跨机构一致"})
        findings.add_item(self.project, pid, "naive_fixes", {"fix": "颜色增强", "exp": eid, "result": "恢复 2 个点"})
        findings.add_item(self.project, pid, "naive_fixes", {"fix": "直方图匹配", "exp": eid2, "result": "恢复 3 个点"})
        findings.add_item(self.project, pid, "prior_work", {"ref": "CARD:x", "gap": "只报告域内结果"})
        rep = gates.gate_pain(self.project, pid)
        self.assertFalse(rep.passed)  # all criteria met, but no human verdict yet
        self.assertTrue(all(c["state"] == "ok" for c in findings.criteria(self.project, records.load(self.project, pid)[0])))
        with self.assertRaises(RHError):  # AI cannot write the verdict field
            records.update(self.project, pid, fields={"verdict": "standing"})
        findings.curate(self.project, pid, "judge", "standing", via="dashboard")
        self.assertTrue(gates.gate_pain(self.project, pid).passed)
        self.assertEqual(status.compute(self.project, refresh=False)["funnel"][4]["count"], 1)

    def test_method_gate_accepts_standing_pain_and_whitelisted_sources(self):
        pid, _ = records.create(self.project, "pain", "来源信号污染表征")
        d = self.project / "research/method"
        mods = [{"name": "Adv", "addresses": [pid], "expected_effect": "跨中心 +5",
                 "borrowed_from": {"title": "Some paper", "venue": "Scientific Reports", "year": 2023}}]
        write_doc(d / "METHOD.md", {"pain": pid, "modules": mods, "framework": "framework.mmd"}, "\n# 方法\n")
        (d / "framework.mmd").write_text("graph TD\nAdv\n")
        (d / "EXPERIMENT_PLAN.md").write_text("| w/o Adv |\n")
        items = gates.gate_method(self.project).items
        self.assertTrue(any("来源不合格" in i["msg"] for i in items))
        self.assertTrue(any("未通过 rh gate pain" in i["msg"] for i in items))


class PlaybookTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.home = mock.patch.dict(os.environ, {"RH_PLAYBOOK_HOME": str(self.tmp / "pbhome")})
        self.home.start()

    def tearDown(self):
        self.home.stop()
        super().tearDown()

    BODY = "\n## 什么时候用\n任何分类任务\n\n## 最小做法\n做一件事\n\n## 看什么信号\n看一个数\n"

    def test_seed_and_pack_entries_are_well_formed_and_general(self):
        self.assertEqual(playbook.lint(None, ("seed", "pack")), [])
        self.assertGreaterEqual(len([e for e in playbook.entries(None) if e["_layer"] == "seed"]), 30)
        fams = playbook.lenses(None)
        self.assertGreaterEqual(len(fams), 6)

    def test_add_search_promote_with_leak_check(self):
        e = playbook.add(self.project, "按来源分组看表征是否可分", "lens", ["来源", "表征"], self.BODY)
        self.assertEqual(e["status"], "needs_check")
        self.assertTrue(playbook.search(self.project, "来源 表征"))
        terms = playbook.leak_terms(None)
        if terms:
            leaky = playbook.add(self.project, "领域条目 " + terms[0], "pitfall", [], self.BODY + terms[0])
            with self.assertRaises(RHError):
                playbook.promote(self.project, leaky["id"])
        playbook.promote(self.project, e["id"])
        self.assertEqual(playbook.get(self.project, e["id"])["_layer"], "general")
        with self.assertRaises(RHError):
            playbook.add(self.project, "缺小节的条目", "lens", [], "\n随便写写\n")

    def test_coverage_counts_lenses_used(self):
        seed_lens = next(e["id"] for e in playbook.entries(None) if e.get("kind") == "lens")
        ledger.new(self.project, "探索", "explore", "看某个镜头下的现象", command="true", expectation="预计没有差异",
                   lens=seed_lens)
        cov = playbook.coverage(self.project)
        self.assertTrue(any(seed_lens in f["used"] for f in cov["families"]))
        self.assertTrue(cov["uncovered"])

    def test_apply_pack_copies_domain_content_into_project(self):
        packs = playbook.pack_manifests()
        self.assertTrue(packs)
        for m in packs:
            name = Path(m["_dir"]).name
            rep = playbook.apply_pack(self.project, name)
            state = read_json(self.project / ".research/packs.json", {})
            self.assertIn(name, state)
            for eid in rep["playbook"]:
                self.assertEqual(playbook.get(self.project, eid)["_layer"], "project")
            again = playbook.apply_pack(self.project, name)
            self.assertEqual(again["playbook"], [])  # never overwrites the project copy


class AITriageTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.cards = mock.patch.dict(os.environ, {"RH_CARDS_HOME": str(self.tmp / "cards")})
        self.cards.start()

    def tearDown(self):
        self.cards.stop()
        super().tearDown()

    def _rows(self, n):
        from rh.lit import library
        rows = [dict(title="Paper %d about shift" % i, year=2024, venue="Some Journal", verify="verified",
                     paper_category="general-algo", method_summary="m", problem_and_setting="p",
                     untested_premise="assumes iid sites" if i == 0 else "none", claims="claims gains")
                for i in range(n)]
        return library.route(self.project, rows, human_review=True, make_cards=False)

    def test_ai_grades_inbox_and_asks_rarely(self):
        from rh.lit import library
        store = self._rows(12)
        keys = list(store)
        decisions = [{"key": k, "tier": "partial", "role": "method", "reason": "提供可借鉴的分析思路"} for k in keys[:8]]
        decisions += [{"key": k, "tier": "ask_human", "role": "map", "reason": "不确定是否与课题设定可比"} for k in keys[8:]]
        with self.assertRaises(RHError):  # four of twelve is a pile, not a question
            library.ai_triage(self.project, decisions, apply=True)
        decisions[-1]["tier"] = "reject"
        preview = library.ai_triage(self.project, decisions)
        self.assertEqual(library.hub(self.project)["n_inbox"], 12)  # preview writes nothing
        res = library.ai_triage(self.project, decisions, apply=True)
        self.assertEqual(len(res["ask_human"]), 3)
        hub = library.hub(self.project)
        self.assertEqual(hub["n_inbox"], 3)
        self.assertTrue(all(p.get("ask_human") for p in hub["inbox"]))
        doubts = (self.project / "research/lit/DOUBTS.md").read_text(encoding="utf-8")
        self.assertIn("assumes iid sites", doubts)
        library.decide(self.project, keys[0], "reject", via="dashboard")
        again = library.ai_triage(self.project, [{"key": keys[0], "tier": "full", "role": "method", "reason": "想改回来再试试"}], apply=True)
        self.assertEqual(again["count"], 0)  # never overrides the researcher


class KnownItemRecallTest(ProjectCase):
    def test_hidden_must_find_titles_never_reach_the_web_prompt(self):
        from rh import webresearch
        from rh.lit import library
        root = library.root(self.project)
        root.mkdir(parents=True, exist_ok=True)
        write_json(root / "library.json", [{"title": "A Must Find Baseline Paper", "venue": "CVPR", "retention_tier": "full"},
                                           {"title": "Another Retained Paper", "venue": "ICCV", "retention_tier": "full"}])
        r = webresearch.build(self.project, "baselines", "强基线", known_items=["A Must Find Baseline Paper"])
        pd = webresearch.find_packet(self.project, r["id"])
        text = "".join(f.read_text(encoding="utf-8") for f in pd.glob("*.md"))
        self.assertNotIn("A Must Find Baseline Paper", text)
        self.assertIn("Another Retained Paper", text)
        self.assertEqual(read_json(pd / "packet.json", {})["known_items"], ["A Must Find Baseline Paper"])
        rec = webresearch.known_recall(["A Must Find Baseline Paper", "Missing One"],
                                       [{"title": "A must-find baseline paper"}])
        self.assertEqual((rec["found"], rec["missing"]), (1, ["Missing One"]))
