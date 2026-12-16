"""Regression checks for the 0.3 handover, using disposable projects only."""
import json
from concurrent.futures import ThreadPoolExecutor
from tests._util import ProjectCase
from rh import collection, constraints, findings, gates, ledger, playbook, records, status, webresearch
from rh.lit import library, venues
from rh.util import RHError, read_doc, write_doc, write_json


class ActiveEvidence(ProjectCase):
    def test_only_inactive_sources_leave_the_working_set(self):
        e = ledger.new(self.project, "试验", "diagnosis", "检查轻量切片差异")["id"]
        oid = records.create(self.project, "obs", "只来自此记录", {"source_exps": [e], "systematic": True})[0]
        fid = findings.new_finding(self.project, "跨组的分数分布有差异", {"exps": [e]})
        keep = findings.new_finding(self.project, "独立文献中的可检验现象", {"origin": "lit"})
        collection.change_experiments(self.project, [e], "archive")
        self.assertEqual([r["id"] for r in findings.board(self.project)["findings"]], [keep])
        self.assertFalse(records.list_records(self.project, "obs"))
        self.assertEqual(records.load(self.project, oid)[0]["id"], oid)
        collection.change_experiments(self.project, [e], "restore", source="bin")
        self.assertIn(fid, [r["id"] for r in findings.board(self.project)["findings"]])
        self.assertTrue(records.list_records(self.project, "obs"))


class Guardrails(ProjectCase):
    def test_invalid_constraints_survive(self):
        path = constraints.path(self.project)
        for raw in ["[", "null", "[0]", '[{"id":"A8"}]', '[{"id":"C1"},{"id":"C1"}]']:
            path.write_text(raw)
            with self.assertRaises(RHError):
                constraints.add(self.project, "不要覆盖原有记录")
            self.assertEqual(path.read_text(), raw)

    def test_import_does_not_reactivate_or_publish(self):
        write_doc(self.project/"research/project.md", {"compute": "两张共享显卡，路径 /local/cache"}, "")
        c = constraints.import_project_fields(self.project)[0]
        self.assertFalse(c["public"])
        constraints.retire(self.project, c["id"], "预算变更", via="dashboard")
        constraints.import_project_fields(self.project)
        self.assertEqual(constraints.active(self.project), [])

    def test_invalid_types_fail_before_writing(self):
        for txt in [12345, ["invalid"], {"a":1}]:
            with self.assertRaises(RHError):
                constraints.add(self.project, txt)
        with self.assertRaises(RHError):
            constraints.add(self.project,"请勿向外发材料",public="false")

    def test_posthoc_text_cannot_replace_expectation(self):
        for expected in ["原来登记的实际预期", None]:
            e = ledger.new(self.project, "对照", "diagnosis", "比较不同组之间的读取误差", expectation=expected)
            f = findings.new_finding(self.project, "观察不同来源的分布", {"exps":[e["id"]], "expected":"改口了"})
            got = records.load(self.project,f)[0]["expected"]
            self.assertIn(expected or "事后补写", got)

    def test_protected_fields_normalize(self):
        pid = records.create(self.project, "pain", "候选")[0]
        for field in (" Verdict ", "TOdo", "next step", " 建议 ", "下一步"):
            with self.assertRaises(RHError):
                records.update(self.project, pid, add={field:["bogus"]})
            with self.assertRaises(RHError):
                records.create(self.project, "pain", "候选", {field:"bogus"})

    def test_evidence_is_real_and_distinct(self):
        fake = {"fix": "处理一", "result":"不显著", "exp":"EXP-900"}
        self.assertNotEqual(findings.criteria(self.project, {"naive_fixes":[fake,fake]})[2]["state"], "ok")
        pid = records.create(self.project, "pain", "候选")[0]
        with self.assertRaises(RHError):
            findings.curate(self.project,pid,"judge","standing",via="dashboard")

    def test_concurrent_evidence(self):
        pid = records.create(self.project, "pain", "候选")[0]
        with ThreadPoolExecutor(5) as pool:
            list(pool.map(lambda i: findings.add_item(self.project, pid, "prior_work", {"ref":str(i),"gap":"未测"}),range(12)))
        self.assertEqual(len(records.load(self.project,pid)[0]["prior_work"]),12)

    def test_dismissed_cannot_be_promoted(self):
        f = findings.new_finding(self.project, "来自实验的分布差异", {})
        findings.curate(self.project, f, "dismiss", via="dashboard")
        with self.assertRaises(RHError):
            findings.curate(self.project, f, "promote", via="dashboard")

class ResearchIntake(ProjectCase):
    def test_hidden_titles_also_removed_from_exclusions_and_instructions(self):
        title = "The Hidden Benchmark of Robustness"
        p = library.root(self.project)
        p.mkdir(exist_ok=True, parents=True)
        write_json(p/"rejected.json", [{"title":title}])
        packet = webresearch.build(self.project, "baselines", "对照", known_items=[title])
        for md in webresearch.find_packet(self.project,packet["id"]).glob("*.md"):
            self.assertNotIn(title,md.read_text())
        with self.assertRaises(RHError):
            webresearch.build(self.project,"baselines","对照",known_items=[title],extra=title.lower())
        constraints.add(self.project, "本领域的专有条件", "topic")
        cross = webresearch.build(self.project,"crossdomain","比较近邻一致性")
        self.assertNotIn("本领域的专有条件", (self.project/cross["full"]).read_text())

    def test_ambiguous_triage_is_not_an_instruction(self):
        rows = [dict(title=title,venue="A",year=2025,verify="verified") for title in ["New paper one", "New paper two"]]
        keys = list(library.route(self.project, rows, human_review=True))
        d = dict(key=keys[0], title=rows[1]["title"], tier="reject", reason="仅作为背景且无关当前问题",role="map")
        self.assertEqual(library.ai_triage(self.project,[d])["count"],0)
        d["key"]="unknown"
        self.assertEqual(library.ai_triage(self.project,[d])["count"],0)
        with library.transaction(self.project) as store:
            store[keys[0]]["title"]=rows[1]["title"]
        d.pop("key")
        self.assertEqual(library.ai_triage(self.project,[d])["count"],0)

    def test_domain_compatibility(self):
        p = library.normalize({"title":"Example", "takeaway_med_data":"旧记录"})
        self.assertEqual(p["takeaway_domain_data"], "旧记录")
        self.assertNotIn("takeaway_med_data", p)
        self.assertEqual(library.normalize(dict(p,takeaway_domain_data="新记录",takeaway_med_data="旧记录"))["takeaway_domain_data"], "新记录")
        self.assertIn("疑点", str(library.doubts([{"untested_premise":"疑点","claims":123}])))

    def test_venue_policy(self):
        for s in ("Proc. ICML", "CVPR 2024 (Highlight)", "NeurIPS 2024 (Spotlight)"):
            self.assertTrue(venues.borrow_check(s)["ok"], s)
        for s in ("Scientific Reports","CVPR Workshop","NeurIPS Datasets and Benchmarks"):
            self.assertFalse(venues.borrow_check(s, lab="DeepMind")["ok"], s)

    def test_repeat_pack_application_preserves_history(self):
        name=next(m["name"] for m in playbook.pack_manifests() if m.get("depends_on"))
        playbook.apply_pack(self.project,name)
        state=playbook.applied(self.project)
        playbook.apply_pack(self.project,name)
        self.assertEqual(state,playbook.applied(self.project))

class ReaderTest(ProjectCase):
    def test_pack_materials_and_method_are_local_and_optional(self):
        from rh.dashboard.server import Views
        view = Views(self.project)
        self.assertEqual(view.summary()["materials"], [])
        mat = self.project/"research/packs/example/desk.json"
        mat.parent.mkdir(parents=True)
        write_json(mat, {"title":"问题", "sections":[{"title":"依据","rows":[{"title":"条件","text":"独立对照"}]}]})
        self.assertFalse(view.summary()["materials"])
        write_json(self.project/".research/packs.json",{"example":{}})
        self.assertEqual(view.summary()["materials"][0]["title"], "问题")
        write_doc(self.project/"research/method/METHOD.md",{"modules":[{"name":"模块","expected_effect":"预期效果","addresses":["F001"],"borrowed_from":{"title":"Paper"}}]}, "")
        self.assertEqual(view.research()["method_chain"][0]["source"],"Paper")

    def test_paper_count_distinguishes_questions(self):
        from rh.dashboard.server import Views
        store = library.route(self.project,[dict(title="A useful source",year=2024,verify="verified",venue="Other")],human_review=True)
        view=Views(self.project)
        self.assertEqual(view.summary()["n_asks"],0)
        library.ai_triage(self.project,[dict(key=next(iter(store)),role="map",tier="ask_human",reason="是否与此前同一版本尚存疑")],apply=True)
        self.assertEqual(view.summary()["n_asks"],1)

    def test_malformed_lists_not_fatal(self):
        from rh.dashboard.server import Views
        records.create(self.project,"finding","发现",dict(exps="example",salience=[]))
        records.create(self.project,"pain","痛点",dict(from_findings="F001"))
        data=Views(self.project).findings_view()
        self.assertEqual(data["findings"][0]["exps"], [])
        self.assertEqual(data["pains"][0]["from_findings"], ["F001"])

    def test_visible_controls_and_drafts(self):
        from rh.dashboard.server import STATIC
        src=(STATIC/"index.html").read_text()
        for s in ("noteDrafts", "only-questions", "method-chain", "paper-doubts","n_asks","data-rid"):
            self.assertIn(s,src)

class PackInstall(ProjectCase):
    def test_opt_in_pack_and_dry_run(self):
        import os, subprocess
        from tests._util import ROOT
        name=next(m["name"] for m in playbook.pack_manifests() if m.get("depends_on"))
        cmd=["bash",str(ROOT/"tools/install.sh"),"--scope","project","--no-bin","--no-agent","--pack",name]
        for dry in (True,False,False):
            run=subprocess.run(cmd+ (["--dry-run"] if dry else []), cwd=self.project,
                               capture_output=True, text=True, env=dict(os.environ,HOME=str(self.tmp)))
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual(name in playbook.applied(self.project),not dry)

    def test_scope_includes_metadata(self):
        src="## 什么时候用\n\n## 最小做法\n\n## 看什么信号"
        with self.assertRaises(RHError):
            playbook.add(self.project,"检查来源字段的专用名称","lens",[],src,scope="general",
                         sources=[{"title":playbook.leak_terms()[0]}])

class LegacyRendering(ProjectCase):
    def test_legacy_entry_does_not_rewrite_card(self):
        from hashlib import sha256
        from unittest.mock import patch
        row=dict(title="Old card", retention_tier="shallow", takeaway_med_data="先前的记录",read_depth="abstract-only")
        row["_rendered"]=sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        with patch.object(library, "sync_card") as update:
            library.publish(self.project,{"test":row})
            update.assert_not_called()
            row['takeaway_domain_data']="更新后的记录"
            library.publish(self.project,{"test":row})
            update.assert_called_once()

class GrowingLibrary(ProjectCase):
    def test_add_two_non_latin_titles(self):
        b="## 什么时候用\n甲\n## 最小做法\n乙\n## 看什么信号\n丙"
        x=playbook.add(self.project,"根据观察提出假设","lens",[],b)
        y=playbook.add(self.project,"对照组的选取依据","lens",[],b)
        self.assertNotEqual(x['id'], y['id'])
        self.assertRegex(y['id'],playbook.ID_RE)

    def test_seed_task_and_family_coverage(self):
        from collections import Counter
        items=[e for e in playbook.entries() if e["_layer"]=="seed"]
        families=Counter(e["family"] for e in items if e["kind"]=="lens")
        self.assertGreaterEqual(len(families),15)
        self.assertGreaterEqual(min(families.values()),6)
        for task in "classification detection segmentation generation representation retrieval video pointcloud multimodal fewshot longtail noise domain continual compression explain llm".split():
            group=[e["kind"] for e in items if task in e.get("applies_to",[])]
            self.assertGreaterEqual(len(group),8,task)
            self.assertEqual(set(group),set(playbook.KINDS),task)
        hits=playbook.search(self.project,"标注",kind="lens", diverse=True, limit=4)
        self.assertEqual(len({e["family"] for e in hits}),4)

class ProvenanceGuards(ProjectCase):
    def test_method_does_not_use_hidden_or_non_evidence_refs(self):
        f=findings.new_finding(self.project,"测试期间可观察的差异",{"origin":"lit"})
        findings.curate(self.project,f,"dismiss",via="dashboard")
        for ref in (f, {"id":"OBS-001"}, None, ["OBS-123"], records.create(self.project,"task","普通任务")[0]):
            write_doc(self.project/"research/method/METHOD.md",{"modules":[{"name":"Test","addresses":[ref]}]},"")
            self.assertTrue(any("addresses" in m["msg"] and m["level"]=="FAIL" for m in gates.gate_method(self.project).items),ref)

    def test_corrupt_constraints_get_a_visible_warning(self):
        from rh.dashboard.server import Views
        constraints.path(self.project).write_text("{")
        self.assertTrue(Views(self.project).summary().get("constraint_error"))


class EvidenceForReaders(ProjectCase):
    def test_reference_and_live_experiment_can_be_inspected(self):
        from rh.dashboard.server import Views
        exp = ledger.new(self.project,"用于核查","diagnosis","验证判断的证据范围")["id"]
        pid = records.create(self.project,"pain","候选问题",{
            "verified_by":[exp], "harm_sources":[{"ref":"标准甲","says":"需要复核","secret":"不展示"}],
            "naive_fixes":[{"fix":"另一种对照","exp":exp,"result":"待核"}],
            "prior_work":[{"ref":"研究乙","gap":"缺少外部证据"}]})[0]
        data=Views(self.project).findings_view()["pains"][0]
        self.assertEqual(data["id"],pid)
        self.assertEqual(data["evidence"]["harm_sources"],[{"ref":"标准甲","says":"需要复核"}])
        self.assertEqual(data["evidence"]["verified_by"],[exp])
        self.assertNotIn("secret",str(data))
        collection.change_experiments(self.project,[exp],"archive")
        self.assertFalse(Views(self.project).findings_view()["pains"])


class FollowupPrivacy(ProjectCase):
    def test_followup_keeps_hidden_items_in_local_metadata_only(self):
        hidden="The Secret Test For Coverage"
        for mode in ["survey", "baselines", "crossdomain"]:
            first=webresearch.build(self.project,mode,"预测不确定性",known_items=[hidden])
            pd=self.project/first["dir"]
            meta=json.loads((pd/"packet.json").read_text())
            meta["known_recall"]={"missing":[hidden]}
            write_json(pd/"packet.json",meta)
            (pd/"papers.jsonl").write_text(json.dumps(dict(title=hidden,verify="unverified"))+"\n")
            again=webresearch.followup(self.project,first["id"])
            for field in ("full","packet","prompt"):
                self.assertNotIn(hidden, (self.project/again[field]).read_text())
            self.assertIn(hidden,json.loads((self.project/again["dir"]/"packet.json").read_text())["known_items"])

class ReviewDelivery(ProjectCase):
    def test_review_shows_explicit_delivery_in_both_places(self):
        from rh.dashboard.server import Views
        tid=records.create(self.project, "task","校对两项记录",{"status":"review","delivery":"缺少原始标尺，暂时只能核对像素。"})[0]
        v=Views(self.project)
        for rows in [v.dispatches()["tasks"], v.summary()["attention"]]:
            self.assertEqual(next(x for x in rows if x["id"]==tid)["delivery"],"缺少原始标尺，暂时只能核对像素。")
