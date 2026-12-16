"""Scoped question coverage and reusable checks in isolated projects."""
from rh import collection, datachecks, ledger, outline, planning, records, status, workspace
from rh.cli import main
from rh.dashboard.server import Views
from rh.util import RHError, write_json
from tests._util import ProjectCase
from tests.test_planning import evidence_fixture


def spec():
    return dict(goal="换设备后为什么失效？", branches=[
        dict(key="scale", question="尺寸还是来源？", scope="now", contrast="保持场景不变，只换尺度"),
        dict(key="other", question="新场景也相同吗？", scope="open", contrast="尚缺另一个真实来源")])


def run_item(title, *prior):
    return dict(title=title, test="配对变化与负对照比较，差异跨零时未定",
                inputs="本轮开始前已有的开发样本", depends_on=list(prior),
                plain="只改一处条件，看判断会不会跟着变", why="研究员想知道换设备后为什么失效",
                steps=["固定同一批样本", "只改这一处条件再判一遍", "和不改时逐个对照"],
                look_for="差异明显超过重复波动才算有影响，反向变化算意外", lane="human")


def choice(focus="breadth"):
    return dict(focus=focus, alternative="还可考察背景变化", unfinished="没有未完成项",
                reason="先区分场景和尺度，才能确定是否需要改变输入",
                lanes=dict(human="研究员点名的尺寸和来源都保留", gradient="还没有可顺着的往轮结果",
                           bold="想过换完全不同的场景，本轮预算不够，没留"))


class OutlineTest(ProjectCase):
    def dispatch(self, prompt, about=None):
        return records.create_dispatch(self.project, prompt, about=about)["task_id"]

    def submit(self, tid, tree, focus="breadth"):
        data = evidence_fixture(self.project, tid)
        data["outline"] = tree
        data["selection"] = choice(focus)
        write_json(self.project / "scratch/input.json", data)
        return records.submit_task_plan(self.project, tid, summary="检查尺寸和来源的影响",
                                        design="按场景比较", cost="一小时", guardrails=["样本整组隔离"],
                                        evidence="scratch/input.json")

    def index(self, tid, **fields):
        write_json(self.project / "scratch/map.json", dict(task=tid, **fields))
        return outline.register(self.project, tid, "scratch/map.json")

    def test_round_trip_and_independent_approvals(self):
        original = "想探索一个问题\n换设备后会不会失效？"
        first = self.dispatch(original)
        parent = self.submit(first, spec())
        self.assertEqual(parent["human_plan"]["review"]["outline"], spec())
        records.update(self.project, first, fields={"status": "done"})
        self.assertIn("新场景也相同吗", status.render(status.compute(self.project, refresh=False)))
        second = self.dispatch("独立问题", [first])
        self.submit(second, spec())
        third = self.dispatch("再看看新场景", [first])
        self.submit(third, dict(spec(), root=first))
        trees = outline.trees(self.project, tid=third)
        self.assertEqual([r["id"] for r in trees[0]["rounds"]], [first, third])
        self.assertEqual(len(outline.trees(self.project)), 2)
        self.assertIn(original, outline.render(trees))
        self.assertIn("尚缺另一个真实来源", outline.render(trees))
        with self.assertRaises(RHError):
            ledger.new(self.project, "未批", "other", "子任务不会继承原有执行权", task=third)
        self.assertFalse(ledger.list_exps(self.project))
        self.assertEqual(main(["task", "tree", third, "--json"]), 0)
        self.assertEqual(Views(self.project).dispatches()["outlines"][third]["outline"]["root"], first)

    def test_confirm_only_named_experiments_and_group_multiple_rounds(self):
        p = self.project
        workspace.init(p, confirm_batches=True)
        workspace.init(p)
        first = self.dispatch("解释换设备的损失")
        def attempt(title, task=first, **kw):
            return ledger.new(p, title, "other", "同一对象匹配对照条件", command="true", task=task, **kw)
        with self.assertRaises(RHError):
            self.submit(first, spec())
        tree = spec()
        tree["branches"][0]["runs"] = [run_item("换尺寸"), run_item("换来源")]
        for invalid in ([], [" "], ["一", "一"], "标题"):
            with self.assertRaises(RHError):
                self.submit(first, dict(tree, branches=[dict(tree["branches"][0], runs=invalid)]))
        with self.assertRaises(RHError):
            self.submit(first, dict(tree, branches=[dict(tree["branches"][1], runs=["不授权"])]))
        self.submit(first, tree)
        with self.assertRaises(RHError):
            attempt("换尺寸")
        self.approve(first)
        for title, kw in [("随便跑", {}), ("换来源", {"task":None}), ("换尺寸", {"tags":["branch:other"]}),
                          ("换来源", {"question_ref":"N9999"})]:
            with self.assertRaises(RHError):
                attempt(title, **kw)
        self.assertEqual(ledger.list_exps(p), [])
        exp = attempt("换尺寸")
        self.assertEqual(exp["tags"], ["branch:scale"])
        self.assertEqual(exp["question_ref"], records.load(p, first)[0]["dispatch"]["note_id"])
        with self.assertRaises(RHError):
            attempt("换尺寸")
        with self.assertRaises(RHError):
            ledger.set_digest(p, exp["id"], category="infra")
        self.assertEqual(ledger.run(p, exp["id"])["status"], "succeeded")
        old = attempt("换来源")
        records.feedback_task(p, first, "重新选择对照")
        with self.assertRaises(RHError):
            ledger.run(p, old["id"])
        update = evidence_fixture(p, first)
        update.update(outline=tree, feedback_count=1, response="调整对照", selection=choice())
        write_json(p/"scratch/input.json", update)
        records.submit_task_plan(p, first, summary="换一组匹配的对照条件", design="分层", cost="一小时",
                                 guardrails=["隔离"], evidence="scratch/input.json")
        self.approve(first)
        with self.assertRaises(RHError):
            ledger.run(p, old["id"])
        second = self.dispatch("换新来源", [first])
        self.submit(second, dict(tree, root=first))
        self.approve(second)
        later = attempt("换尺寸", second)
        rows = Views(p).experiments()["rows"]
        self.assertEqual({r["line"]["root"] for r in rows}, {first})
        self.assertEqual({r["line"]["question"] for r in rows}, {"尺寸还是来源？"})
        collection.change_experiments(p, [later["id"]], "archive")
        with self.assertRaises(RHError):
            attempt("换尺寸", second)
        attempt("工具自测", task=None, category="infra")

    def test_mainline_not_a_plan_and_only_human_picks_can_run(self):
        p = self.project
        workspace.init(p, confirm_batches=True)
        root = records.create_dispatch(p, "先研究跨场景问题", mode="mainline")["task_id"]
        with self.assertRaises(RHError):
            records.create_dispatch(p, "先跑", root=root)
        with self.assertRaises(RHError):
            self.submit(root, spec())
        brief = dict(task=root, goal="模型哪里失效", decision="是否需要调整输入", boundary="只用开发集",
                     angles=[dict(key="scale", question="尺度？"), dict(key="context", question="背景？")])
        write_json(p/"scratch/frame.json", brief)
        outline.frame(p, root, "scratch/frame.json")
        self.assertFalse(outline.trees(p)[0]["rounds"])
        self.assertIn("是否需要调整输入", status.render(status.compute(p, refresh=False)))
        tid = records.create_dispatch(p, "第一轮", root=root)["task_id"]
        self.assertEqual(outline.trees(p, tid=tid)[0]["root"], root)
        tree = spec()
        tree["branches"][0]["runs"] = [run_item("尺寸"), run_item("背景")]
        with self.assertRaises(RHError):
            self.submit(tid, tree, "deepen")
        meta = self.submit(tid, tree)
        version = records.review_version(meta)
        for invalid in (None, [], ["不在清单"], ["尺寸", "尺寸"]):
            with self.assertRaises(RHError):
                records.approve_task(p, tid, via="dashboard", version=version, selected=invalid)
        records.approve_task(p, tid, via="dashboard", version=version, selected=["尺寸"])
        with self.assertRaises(RHError):
            ledger.new(p, "背景", "other", "人类取消勾选不能启动", task=tid)
        snap = outline.overview(outline.trees(p)[0])
        self.assertEqual(snap["angles"][0]["pending"], [tid+" 尺寸"])
        self.assertEqual(snap["angles"][0]["skipped"], [tid+" 背景"])
        exp = ledger.new(p, "尺寸", "other", "检验当前的尺寸条件影响", command="true", task=tid)
        eid = exp["id"]
        later = records.create_dispatch(p, "第二轮", root=root)["task_id"]
        tree["branches"][0]["runs"] = [run_item("定位边界", eid)]
        with self.assertRaises(RHError):
            self.submit(later, tree, "deepen")
        ledger.run(p, eid)
        ledger.close(p, eid, "inconclusive", "只保留在详细视图的结果")
        with self.assertRaises(RHError):
            outline._check_prior(p, meta, {"root":root}, [eid])
        self.submit(later, tree, "deepen")
        self.approve(later)
        with self.assertRaises(RHError):
            ledger.new(p, "定位边界", "other", "不能更换为本轮的其他实验", task=later, compare_to="EXP-002")
        nxt = ledger.new(p, "定位边界", "other", "重复验证是否存在尺度边界", task=later, command="true")
        summary = outline.overview(outline.trees(p, tid=later)[0])
        self.assertEqual(summary["angles"][0]["reviewed"], 1)
        self.assertIn("背景？", str(summary))
        self.assertNotIn("只保留在详细视图", str(summary))
        self.assertEqual(len(Views(p).dispatches()["lines"]), 1)
        records.feedback_task(p, root, "修改主线范围")
        with self.assertRaises(RHError):
            ledger.run(p, nxt["id"])

    def test_archiving_one_run_keeps_the_remaining_approved_work(self):
        p = self.project
        workspace.init(p, confirm_batches=True)
        tid = self.dispatch("逐项取舍")
        tree = spec()
        tree["branches"][0]["runs"] = [run_item("尺寸"), run_item("来源")]
        self.submit(tid, tree)
        self.approve(tid)
        records.update(p, tid, fields={"status": "in_progress"})
        def register(title):
            return ledger.new(p, title, "other", "两种材料分别检验变化", command="true", task=tid)
        first = register("尺寸")
        collection.change_experiments(p, [first["id"]], "archive")
        active = outline.trees(p, tid=tid)[0]
        self.assertEqual(active["rounds"][0]["selected"], ["来源"])
        self.assertEqual(outline.overview(active)["angles"][0]["pending"], [tid + " 来源"])
        card = Views(p).dispatches()["dispatches"][0]
        self.assertEqual(card["dispatch"]["selected"], ["来源"])
        self.assertEqual([r["title"] for r in card["human_plan"]["review"]["outline"]["branches"][0]["runs"]], ["来源"])
        with self.assertRaises(RHError):
            register("尺寸")
        second = register("来源")
        self.assertEqual(ledger.run(p, second["id"])["status"], "succeeded")

    def test_skip_is_bound_to_review_and_grants_no_permission(self):
        p = self.project
        workspace.init(p, confirm_batches=True)
        tid = self.dispatch("可以略过的一轮")
        tree = spec()
        tree["branches"][0]["runs"] = [run_item("尺寸")]
        meta = self.submit(tid, tree)
        version = records.review_version(meta)
        with self.assertRaises(RHError):
            records.complete_task(p, tid, skip_version="stale")
        result = records.complete_task(p, tid, skip_version=version)
        self.assertEqual(result["dispatch"]["stage"], "skipped")
        self.assertEqual(result["dispatch"]["selected"], [])
        self.assertIsNone(records.approved_scope(p, tid))
        self.assertEqual(outline.overview(outline.trees(p)[0])["angles"][0]["skipped"], [tid+" 尺寸"])
        with self.assertRaises(RHError):
            records.approve_task(p, tid, via="dashboard", version=version, selected=["尺寸"])
        with self.assertRaises(RHError):
            ledger.new(p, "尺寸", "other", "没有勾选不能登记实验", task=tid)

    def test_changing_selected_titles_invalidates_approval(self):
        p = self.project
        workspace.init(p, confirm_batches=True)
        tid = self.dispatch("只选择一项")
        tree = spec()
        tree["branches"][0]["runs"] = [run_item("尺寸"), run_item("来源")]
        meta = self.submit(tid, tree)
        records.approve_task(p, tid, via="dashboard", version=records.review_version(meta), selected=["尺寸"])
        records.check_dispatch_approval(p, tid)
        disp = records.load(p, tid)[0]["dispatch"]
        records.update(p, tid, fields={"dispatch": dict(disp, selected=["来源"])})
        with self.assertRaises(RHError):
            records.check_dispatch_approval(p, tid)

    def test_only_selected_items_need_their_prior_evidence_at_approval(self):
        p = self.project
        workspace.init(p, confirm_batches=True)
        tid = self.dispatch("先核对尺寸")
        tree = spec()
        tree["branches"][0]["runs"] = [run_item("尺寸")]
        self.submit(tid, tree)
        self.approve(tid)
        eid = ledger.new(p, "尺寸", "other", "测量尺寸对结果的影响", task=tid, command="true")["id"]
        ledger.run(p, eid)
        ledger.close(p, eid, "inconclusive", "尺寸的影响尚未确定")
        later = self.dispatch("准备独立的其他对照", [tid])
        tree["branches"][0]["runs"] = [run_item("再查尺寸", eid), run_item("查来源")]
        meta = self.submit(later, dict(tree, root=tid))
        collection.change_experiments(p, [eid], "archive")
        version = records.review_version(meta)
        with self.assertRaises(RHError):
            records.approve_task(p, later, via="dashboard", version=version, selected=["再查尺寸"])
        records.approve_task(p, later, via="dashboard", version=version, selected=["查来源"])
        ledger.new(p, "查来源", "other", "独立检验来源变化的影响", task=later)

    def test_malformed_or_unrelated_spec_leaves_task_intact(self):
        a = self.dispatch("先比较 A")
        b = self.dispatch("再比较 B")
        before = records.load(self.project, b)
        for bad in (dict(spec(), root=a), dict(spec(), root=b), dict(spec(), root="T999"),
                    dict(spec(), branches=[]), dict(spec(), branches=spec()["branches"] * 2),
                    dict(spec(), branches=[dict(spec()["branches"][0], scope="approved")])):
            with self.assertRaises(RHError):
                self.submit(b, bad)
        self.assertEqual(before, records.load(self.project, b))
        with self.assertRaises(RHError):
            outline.trees(self.project, tid="T999")

    def test_live_joins_do_not_infer_answers_or_resurrect_removed_results(self):
        tid = self.dispatch("总问题")
        original = records.load(self.project, tid)
        self.index(tid, outline=spec())
        self.assertEqual(records.load(self.project, tid), original)
        self.assertIsNone(records.approved_scope(self.project, tid))
        exp = dict(id="EXP-999", task=tid, title="对照一", kind="explore", status="running",
                   tags=["branch:scale"], _dir="scratch")
        infra = dict(exp, id="EXP-998", tags=["infra", "branch:other"])
        orphan = dict(exp, id="EXP-997", tags=["branch:typo"])
        def row(*exps):
            return outline.trees(self.project, exps=list(exps))[0]["rounds"][0]
        live = row(exp, infra, orphan)
        self.assertEqual(live["infra"], 1)
        self.assertEqual([e["id"] for e in live["unassigned"]], [orphan["id"]])
        self.assertEqual(live["branches"][0]["state"], "进行中")
        self.assertEqual(live["branches"][1]["experiments"], [])
        exp.update(status="succeeded")
        self.assertEqual(row(exp)["branches"][0]["state"], "待复盘")
        exp.update(conclusion=dict(verdict="inconclusive", text="旧的摘要不能补回"))
        write_json(self.project / "scratch/reader.json", {"takeaway": "", "title": "人类改写"})
        branch = row(exp)["branches"][0]
        self.assertEqual(branch["experiments"][0]["takeaway"], "")
        self.assertEqual(branch["experiments"][0]["title"], "人类改写")
        self.assertNotIn(exp["id"], str(row()))

    def test_conditional_experiments_keep_their_actual_state(self):
        tid = self.dispatch("探索两种场景")
        tree = spec()
        tree["branches"][0]["scope"] = "conditional"
        self.index(tid, outline=tree)
        exp = dict(id="EXP-999", task=tid, title="同图", kind="explore", status="succeeded",
                   tags=["branch:scale"], conclusion={"verdict": "inconclusive", "text": "尚无判定"})
        result = outline.trees(self.project, exps=[exp])
        self.assertEqual(result[0]["rounds"][0]["branches"][0]["state"], "结论未定")
        lines = outline.summary(result)
        self.assertIn("尺寸还是来源", next(s for s in lines if "尚无明确判定" in s))
        self.assertNotIn("尺寸还是来源", next(s for s in lines if "尚无关联" in s))

    def test_mapping_filters_by_task_and_category_and_preserves_ledger(self):
        tid = self.dispatch("补索引")
        other = self.dispatch("另外一件事")
        self.index(tid, outline=spec())
        exp = ledger.new(self.project, "历史活动记录", "other", "检验旧任务的归类方式")
        eid = exp["id"]
        ledger.set_digest(self.project, eid, task=tid, category="research")
        before = ledger.load_meta(self.project, eid)
        self.index(tid, links={eid: ["scale"]})
        self.assertEqual(ledger.load_meta(self.project, eid), before)
        self.assertEqual(Views(self.project).dispatches()["outlines"][tid]["links"][eid], ["scale"])
        self.index(other, outline=spec())
        for t, links in [(other, {eid: ["scale"]}), (tid, {eid: ["wrong"]}), (tid, {"EXP-999": ["scale"]})]:
            with self.assertRaises(RHError):
                self.index(t, links=links)
        ledger.set_digest(self.project, eid, category="infra")
        with self.assertRaises(RHError):
            self.index(tid, links={eid: ["scale"]})
        self.assertNotIn(eid, str(outline.trees(self.project)))
        self.assertEqual(Views(self.project).dispatches()["outlines"][tid]["links"], {})


class DataChecksTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.base = self.tmp / "releases"
        self.base.mkdir()
        (self.base / "groups.csv").write_text("source,unit")
        (self.project / "scratch/check.txt").write_text("grouping by source")
        self.row = dict(id="first-v1", name="Source-A+", aliases=["样本甲"], version="v1", scope="训练组",
                        group="母图", facts="已知事实", limit="不能外推", sources=["scratch/check.txt"],
                        manifests=["groups.csv"])

    def save(self, *rows):
        write_json(self.project / "scratch/import.json", {"checks": rows})
        return datachecks.record(self.project, "scratch/import.json", self.base)

    def test_alias_scope_fingerprints_and_version(self):
        self.assertEqual(self.save(self.row), 1)
        self.assertEqual(self.save(self.row), 0)
        def lookup(**kw):
            return datachecks.find(self.project, "sourceaPLUS", **kw)
        self.assertEqual(lookup()["checks"][0]["changed"], [])
        self.assertFalse(lookup()["checks"][0]["manifest_checked"])
        self.assertIn("已知事实", datachecks.render(lookup(base=self.base)))
        self.assertNotIn("已知事实", datachecks.render(lookup(version="v2")))
        self.assertEqual(datachecks.find(self.project, "未知")["checks"], [])
        self.assertEqual(datachecks.find(self.project, "样本甲")["checks"][0]["scope"], "训练组")
        (self.base / "groups.csv").write_text("different split")
        self.assertEqual(lookup(base=self.base)["checks"][0]["changed"], ["groups.csv"])
        (self.project / "scratch/check.txt").write_text("different evidence")
        self.assertNotIn("已知事实", datachecks.render(lookup()))
        with self.assertRaises(RHError):
            self.save(self.row)
        self.assertEqual(main(["data", "find", "样本甲", "--use", "split", "--json"]), 0)

    def test_rejects_missing_or_out_of_scope_files_atomically(self):
        (self.base / "outside.csv").symlink_to(self.project / "scratch/check.txt")
        for invalid in (dict(manifests=["outside.csv"]), dict(manifests=["../private.csv"]),
                        dict(manifests=["unknown.zip"]), dict(sources=["scratch/missing.txt"]),
                        dict(sources=[]), dict(group="")):
            with self.assertRaises(RHError):
                self.save(self.row, dict(self.row, id="bad", **invalid))
        self.assertFalse(datachecks.path(self.project).exists())

    def test_sources_cannot_use_unfiltered_indexes(self):
        for filename in ("research/requests.json", "research/data-checks.json"):
            write_json(self.project / filename, {})
            with self.assertRaises(RHError):
                planning._read(self.project, filename, ("research",))
            with self.assertRaises(RHError):
                self.save(dict(self.row, sources=[filename]))

    def test_scoped_experiment_sources_and_changed_documents(self):
        exp = ledger.new(self.project, "核对", "other", "用公开清单核实归属分组")
        table = exp["_dir"] + "/groups.csv"
        (self.project / table).write_text("group,count")
        self.save(dict(self.row, sources=[table]))
        self.assertEqual(datachecks.find(self.project)["checks"][0]["facts"], "已知事实")
        (self.project / table).write_text("version,group,count")
        change = datachecks.find(self.project)["checks"][0]
        self.assertNotIn("facts", change)
        self.assertEqual(change["changed"], [table])
        for path in ("experiments/../scratch/check.txt", "research/data-checks.json", ".research/secret.json"):
            with self.assertRaises(RHError):
                self.save(dict(self.row, id="other", sources=[path]))
