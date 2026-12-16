"""Offline transfer workflow, isolation, publication evidence and ranking controls."""
import json
import os
import sqlite3
from contextlib import closing
from unittest import mock

from tests._util import ProjectCase
from rh import webresearch as web
from rh.atlas import borrow
from rh.atlas.store import Atlas
from rh.lit import library, transfer
from rh.util import RHError

BRIEF = dict(pain="边界在去噪后变钝", status="side_effect", preserve="保留原来的降噪收益",
             constraints="不使用配对样本", structure="局部突变被平均", alternatives="采样或平滑",
             gap="查语音和遥感", queries=dict(near="image denoising edges", far="audio preserve discontinuity",
                                             operation="adaptive smoothing strength", counter="oversmoothing false edges"))


class BorrowTest(ProjectCase):
    def setUp(self):
        super().setUp()
        os.environ.update(RH_ATLAS_HOME=str(self.tmp/"atlas"), RH_CARDS_HOME=str(self.tmp/"cards"),
                          RH_LIT_CACHE=str(self.tmp/"litcache"))

    def test_brief_scope_and_privacy(self):
        (self.project/"research/lit/library.json").write_text('[{"title":"unpublished-note"}]')
        r = web.build(self.project, "crossdomain", BRIEF["pain"], brief=BRIEF)
        text = (self.project/r["full"]).read_text()
        for value in ("保留原来的降噪收益", "无需获奖", "顶刊", "非正式轨道", "relevance", "fit", "反证",
                      "新问题", *BRIEF["queries"].values()):
            self.assertIn(value, text)
        for value in ("unpublished-note", "其次检索", "非优先来源", "exception_note", "附件 PACKET.md"):
            self.assertNotIn(value, text)
        for bad in (dict(BRIEF, raw="private"), dict(BRIEF, status="ok"), dict(BRIEF, gap="/public/home/test"),
                    dict(BRIEF, pain="patient_id:123"), dict(BRIEF, preserve="OBS-012"),
                    dict(BRIEF, queries=dict(BRIEF["queries"], near=BRIEF["queries"]["far"]))):
            with self.assertRaises(RHError):
                transfer.validate(bad)
        with self.assertRaises(RHError):
            web.build(self.project, "crossdomain", "x", idea_id="I001")

    def test_eligibility(self):
        row = dict(verify="verified", year=2026, matched_year=2026, venue="TPAMI", venue_type="journal",
                   url="https://ieeexplore.ieee.org/document/23", method_summary="x", relevance="y", evidence_loc="Table 2",
                   matched_venue="IEEE Transactions on Pattern Analysis and Machine Intelligence")
        self.assertFalse(transfer.screen(self.project, row))
        for patch in (dict(venue="arXiv"), dict(matched_venue="CVPR Workshop"), dict(matched_year=2024),
                      dict(verify="verify_pending"), dict(url="https://ieee.org.example.com/123"),
                      dict(url="https://doi.org/10.1000/fake"), dict(warnings=["conflict"]),
                      dict(venue_type="workshop"), dict(relevance=None), dict(url="https://openreview.net/"),
                      dict(venue="PLOS ONE", matched_venue="PLOS ONE")):
            self.assertTrue(transfer.screen(self.project, dict(row, **patch)))

    def test_crossdomain_verified_is_pending_others_quarantined(self):
        r = web.build(self.project, "crossdomain", BRIEF["pain"], brief=BRIEF)
        d = self.project/r["dir"]
        rows = [dict(title=title, year=2024, venue="CVPR", venue_type="conference-main", route="far",
                     url="https://openaccess.thecvf.com/content/CVPR2024/html/" + title + ".html", fit="direct",
                     evidence_loc="abstract", relevance="mapping", method_summary="op", honor="award",
                     source_review="fake", retention_tier="full", card="CARD:fake") for title in
                ("An example paper", "An excluded paper", "An uncertain paper")]
        rows[1]["venue_type"] = "workshop"
        fence = chr(96)*3
        web.save_reply(self.project, r["id"], "\n".join(
            fence+"paper\n"+"\n".join(f"{k}: {v}" for k,v in p.items())+"\n"+fence for p in rows))
        matches = [dict(status="verified", matched=dict(year=2024, venue="CVPR", title=p["title"])) for p in rows]
        matches[-1]["matched"]["venue"] = "arXiv"
        with mock.patch("rh.lit.verify.verify_many", return_value=dict(total=3, papers=matches)), \
                mock.patch("rh.atlas.store.import_rows") as add:
            res = web.ingest(self.project, r["id"])
            add.assert_not_called()
        self.assertEqual((res["quarantined"], res["inbox_at_ingest"], res["cards_created"]), (2,1,[]))
        self.assertIn("轨道", (d/"SUSPECTS.md").read_text())
        self.assertEqual(web.retriage(self.project,r["id"])["inbox"], 1)
        self.assertEqual(json.loads((self.project/"research/lit/library.json").read_text()), [])
        item, = library.hub(self.project)["inbox"]
        self.assertEqual(item["fit"], "unknown")
        self.assertEqual(item["relevance"], "mapping")
        self.assertNotIn("source_review", item)
        follow = web.followup(self.project,r["id"])
        self.assertIn("无需获奖", (self.project/follow["full"]).read_text())

    def test_keeps_lexical_and_distinct_semantic(self):
        seq = {"bm25":[[10,11],[20],[30],[40]],"whole":[[11],[21],[31],[41]],"action":[[11],[21],[31],[41]]}
        main,extra,bad = borrow.select_candidates(seq,3)
        self.assertEqual(main,[10,20,30])
        self.assertIn(11,extra)
        self.assertFalse(set(main).intersection(extra))
        self.assertIn(40,bad)
        self.assertEqual(borrow.method_order(seq, 3), [11, 21, 31])
        self.assertEqual(borrow.method_order({"bm25":seq["bm25"]}, 3), [])
        self.assertEqual(borrow.fuse([[9,4],[4,8]])[0],4)
        self.assertIn("without", borrow.conditions("We evaluate without target data.")[0])

    def test_roster_excludes_uncertain_and_rejects_stale(self):
        with Atlas() as a:
            with self.assertRaises(RHError):
                borrow.roster(a)
            for title in ("Image denoising edges", "Image denoising noise"):
                a.upsert(dict(venue="ICLR",year=2023,title=title,abstract="Adaptive smoothing strength.",tier="oral"),"test")
            a.db.execute("CREATE VIEW methods_core AS SELECT id AS paper_id,title,abstract FROM papers WHERE id=1")
            a.db.commit()
            path = a.path
            with closing(sqlite3.connect(borrow.index_path(a))) as db, db:
                db.execute("CREATE TABLE info(data TEXT)")
                db.execute("INSERT INTO info VALUES(?)",(json.dumps(dict(fingerprint="old",schema=1,model=borrow.MODEL)),))
        with Atlas(path,read_only=True) as a:
            engine = borrow.Search(a)
            try:
                result = engine.find(a,BRIEF,3)
            finally:
                engine.close()
        self.assertEqual(result["channels"], ["bm25"])
        self.assertIn("名单变更", result["warning"])
        self.assertEqual([v["ref"] for v in result["candidates"]], ["atlas:1"])

    def test_local_only_approved_terms(self):
        base = dict(verify="verified",venue="CVPR",retention_tier="full",title="Image denoising edges",key="ok")
        rows = [base,dict(base,key="other",venue="unknown"),dict(base,key="pending",retention_tier="inbox"),
                dict(base,key="unverified",verify="unverified"),dict(base,retention_tier="partial",keep_focus="med_data")]
        (self.project/"research/lit/library.json").write_text(json.dumps(rows))
        self.assertEqual([v["key"] for v in borrow.project_candidates(self.project,BRIEF)],["ok"])
