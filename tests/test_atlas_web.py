"""Venue atlas (store, harvest parsers, search, gaps) and the GPT-web courier loop."""
from __future__ import annotations

import io
import json
import os
from contextlib import redirect_stdout
from unittest import mock

from tests._util import FIXTURES, ProjectCase

from rh import cli, notes, webresearch
from rh.atlas import harvest as H
from rh.atlas import store as atlas_store
from rh.atlas.store import Atlas, norm_tier, norm_venue
from rh.lit import http

PAPERLISTS = [
    {"title": "Dark Channel Statistics for Sparse Lesion Detection in CT", "status": "Oral", "track": "main",
     "abstract": "We detect small lesions in CT scans of patients using a statistical prior and a focal loss.",
     "author": "A. One, B. Two", "site": "https://x/1", "openreview": "https://openreview.net/forum?id=abc123"},
    {"title": "Optimal Transport Token Merging for Efficient Vision Transformers", "status": "Highlight", "track": "main",
     "abstract": "Token merging with optimal transport and Sinkhorn iterations speeds up image classification."},
    {"title": "Sinkhorn Matching for Point Cloud Registration", "status": "Award Candidate", "track": "main",
     "abstract": "Optimal transport with Sinkhorn yields robust point clouds registration for 3D reconstruction of scenes."},
    {"title": "Optimal Transport Label Assignment for Object Detection", "status": "Poster", "track": "main",
     "abstract": "Object detection label assignment as optimal transport solved by Sinkhorn."},
    {"title": "A Rejected Paper", "status": "Reject", "track": "main", "abstract": "nope"},
]

OPENREVIEW = {"notes": [
    {"id": "or1", "content": {"title": {"value": "Wasserstein Curriculum for Diffusion Models"},
                              "abstract": {"value": "Optimal transport curriculum for diffusion model training."},
                              "venue": {"value": "ICLR 2024 oral"}, "venueid": {"value": "ICLR.cc/2024/Conference"},
                              "keywords": {"value": ["diffusion", "optimal transport"]}, "pdf": {"value": "/pdf/or1.pdf"}}},
    {"id": "or2", "content": {"title": {"value": "Some Submission"}, "venue": {"value": "Submitted to ICLR 2024"}}},
    {"id": "or3", "content": {"title": "Old Style Paper", "venue": "ICLR 2022 Spotlight", "abstract": "v1 shape"}},
]}

DBLP = {"result": {"hits": {"@total": "2", "hit": [
    {"info": {"title": "Boundary-Aware Segmentation of Small Liver Lesions.", "year": "2024", "doi": "10.1007/x-1",
              "authors": {"author": [{"text": "C. Three"}, {"text": "D. Four"}]}, "ee": "https://doi.org/10.1007/x-1"}},
    {"info": {"title": "Proceedings Front Matter", "type": "Editorship", "year": "2024"}}]}}}

MICCAI_HTML = """<ul><li>
 &bullet; <b>3D Spine Shape Estimation from Single 2D DXA</b>
 <span>[<a href="https://papers.miccai.org/miccai-2024/paper/1861_paper.pdf">PDF</a>]
 [<a href="/miccai-2024/001-Paper1861.html">Paper Information and Reviews</a>]
 <pre>@InProceedings{ x,
   author = { Bourigault, Emmanuelle and Zisserman, Andrew },
   title = { { 3D Spine Shape Estimation from Single 2D DXA } }, }</pre></span></li>
 <li>&bullet; <b>Second &amp; Paper</b> [<a href="/miccai-2024/002-Paper1908.html">x</a>]</li></ul>"""

REPLY = """这是分析报告……

```paper
title: Single Image Haze Removal Using Dark Channel Prior
year: 2009
venue: CVPR 2009
honor: best paper
arxiv: unknown
code: none
role: cross-domain
route: cross-domain
relevance: high
read_priority: must-read
problem: 只有一张雾图，求不出透射率
assumption: 以前的方法默认需要多张图
mechanism: 无雾图局部最小值接近 0 的统计先验
  （第二行续写）
transferable: 用统计先验替代学习
limitations: 天空区域失效
why_for_us: CT 噪声估计也可以找统计先验
evidence: full-text, Sec.3
```

```paper
title: Quantum Hyperbolic Lesion Transformers
year: 2024
venue: CVPR 2024
honor: oral
role: baseline
relevance: high
read_priority: must-read
```

```paper
title: …
```
"""


class AtlasTest(ProjectCase):
    def setUp(self):
        super().setUp()
        os.environ["RH_ATLAS_HOME"] = str(self.tmp / "atlas")
        os.environ["RH_CARDS_HOME"] = str(self.tmp / "cards")

    def _load(self, at):
        p = self.tmp / "pl" / "cvpr"
        p.mkdir(parents=True)
        (p / "cvpr2024.json").write_text(json.dumps(PAPERLISTS), encoding="utf-8")
        rows = []
        for v, y, path in H.paperlists_files(self.tmp / "pl", ["CVPR"], [2024]):
            rows += H.parse_paperlists(path, v, y)
        return at.import_rows(rows, "paperlists")

    def test_norms(self):
        self.assertEqual(norm_venue("nips"), "NeurIPS")
        self.assertEqual(norm_venue("ACM Multimedia 2023"), "ACM-MM")
        self.assertEqual(norm_tier("ICLR 2024 oral"), "oral")
        self.assertEqual(norm_tier("Award Candidate"), "award")
        self.assertIsNone(norm_tier("Submitted to ICLR 2024"))
        self.assertIsNone(norm_tier("Reject"))
        self.assertEqual(norm_tier("Highlight"), "highlight")

    def test_import_merge_search_gaps(self):
        with Atlas() as at:
            r = self._load(at)
            self.assertEqual((r["added"], r["skipped"]), (4, 0))  # the rejected row is dropped by the parser
            or_rows = H.parse_openreview_notes(OPENREVIEW["notes"], "ICLR", 2024)
            self.assertEqual([x["title"] for x in or_rows], ["Wasserstein Curriculum for Diffusion Models",
                                                              "Some Submission", "Old Style Paper"])
            at.import_rows(or_rows, "openreview")
            # tier upgrade + source merge on a duplicate from another source
            at.import_rows([{"venue": "CVPR", "year": 2024, "title": "Optimal transport token merging for efficient "
                             "vision transformers.", "tier": "oral"}], "gpt-web:WR-009")
            p = at.paper("Optimal Transport Token Merging for Efficient Vision Transformers")
            self.assertEqual(p["tier"], "oral")
            self.assertIn("gpt-web:WR-009", p["sources"])
            self.assertIn("optimal-transport", p["mechanisms"])
            self.assertEqual(at.paper("atlas:%d" % p["id"])["id"], p["id"])  # the form search results print
            lesion = at.paper("Dark Channel Statistics for Sparse Lesion Detection in CT")
            self.assertIn("medical", lesion["domains"])
            hits = at.search("optimal transport sinkhorn", not_domain="medical")
            self.assertTrue(hits)
            self.assertEqual(hits[0]["tier"], "award")  # tier boost ranks the award first
            self.assertNotIn("medical", ",".join(h["domains"] or "" for h in hits))
            rated = hits[-1]["id"]
            at.add_note(rated, "医学里没人这么做过，值得借", 5, "human")
            again = at.search("optimal transport sinkhorn", not_domain="medical")
            before = [h["id"] for h in hits].index(rated)
            after = [h["id"] for h in again].index(rated)
            self.assertLess(after, before)  # a human 5★ rating lifts it
            self.assertEqual(again[after]["rating"], 5)
            g = at.gaps("medical", min_tier="highlight", min_count=1)
            mech = {c["mechanism"] for c in g["candidates"]}
            self.assertIn("optimal-transport", mech)
            cov = at.coverage(["CVPR", "ICLR"], [2024])
            self.assertEqual(cov["cells"]["CVPR 2024"]["tiers"].get("award"), 1)
            self.assertEqual(cov["cells"]["ICLR 2024"]["missing"], ["no-award"])

    def test_atlas_dashboard_reads_without_writes_and_marks_off_years(self):
        import sqlite3
        from rh.dashboard.server import Views
        with Atlas() as at:
            self.assertTrue(at.coverage(["ICCV"], [2024])["cells"]["ICCV 2024"]["off_year"])
            self.assertFalse(at.coverage(["ECCV"], [2025])["cells"]["ECCV 2025"]["missing"])
        with Atlas(read_only=True) as at, self.assertRaises(sqlite3.OperationalError):
            at.db.execute("CREATE TABLE guard_check (id INTEGER)")
        result = Views(self.project).atlas()
        self.assertEqual(result["years"], list(range(atlas_store.CURRENT_YEAR - 5, atlas_store.CURRENT_YEAR + 1)))

    def test_python_bm25_fallback(self):
        with mock.patch.dict(os.environ, {"RH_ATLAS_NO_FTS": "1"}):
            with Atlas(self.tmp / "nofts" / "atlas.db") as at:
                self.assertFalse(at.fts)
                self._load(at)
                hits = at.search("sinkhorn registration")
                self.assertEqual(hits[0]["title"], "Sinkhorn Matching for Point Cloud Registration")

    def test_digests_and_chinese_query(self):
        with Atlas() as at:
            self._load(at)
            batch = at.digest_batch(10)
            self.assertEqual(len(batch), 3)  # honored tiers only by default (the poster is excluded)
            r = at.import_digests([{"atlas_id": batch[0]["atlas_id"], "problem": "小目标在噪声里看不见",
                                    "mechanism": "统计先验", "transferable": "任何病态逆问题"},
                                   {"atlas_id": 9999, "problem": "x"}], by="gpt-web")
            self.assertEqual(r, {"digests_added": 1, "digests_skipped": 1})
            hits = at.search("病态逆问题")
            self.assertEqual(hits[0]["id"], batch[0]["atlas_id"])
            self.assertEqual(len(at.digest_batch(10)), 2)

    def test_dblp_miccai_parsers_and_table(self):
        rows, total = H.parse_dblp(json.dumps(DBLP), "MICCAI", 2024)
        self.assertEqual((len(rows), total), (1, 2))
        self.assertEqual(rows[0]["title"], "Boundary-Aware Segmentation of Small Liver Lesions")
        m = H.parse_miccai_index(MICCAI_HTML, 2024)
        self.assertEqual([x["title"] for x in m], ["3D Spine Shape Estimation from Single 2D DXA", "Second & Paper"])
        self.assertEqual(m[0]["authors"], ["Bourigault, Emmanuelle", "Zisserman, Andrew"])
        self.assertTrue(m[0]["pdf"].endswith("1861_paper.pdf"))
        csvp = self.tmp / "awards.csv"
        csvp.write_text("venue,year,tier,title,url\nMICCAI,2024,award,Boundary-Aware Segmentation of Small Liver Lesions,u\n",
                        encoding="utf-8")
        with Atlas() as at:
            at.import_rows(rows, "dblp")
            at.import_rows(H.read_table(csvp), "manual")
            self.assertEqual(at.paper("Boundary-Aware Segmentation of Small Liver Lesions")["tier"], "award")

    def test_openreview_harvest_with_mocked_http(self):
        def web(url, headers, timeout):
            self.assertIn("content.venueid=ICLR.cc%2F2024%2FConference", url)
            return 200, json.dumps(OPENREVIEW)

        with mock.patch.object(http, "FETCH", web):
            rows, info = H.openreview("ICLR", 2024)
        self.assertEqual(info["pages"], 1)
        self.assertEqual(len(rows), 3)

        def refused(url, headers, timeout):
            return 403, '{"name": "ChallengeRequiredError"}'

        with mock.patch.object(http, "FETCH", refused):
            rows, info = H.openreview("ICLR", 2024)
        self.assertEqual(rows, [])
        self.assertIn("OPENREVIEW_USERNAME", info["hint"])

    def test_cli(self):
        p = self.tmp / "pl" / "cvpr"
        p.mkdir(parents=True)
        (p / "cvpr2024.json").write_text(json.dumps(PAPERLISTS), encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli.main(["atlas", "import-paperlists", str(self.tmp / "pl"), "--years", "2023-2024"]), 0)
            self.assertEqual(cli.main(["atlas", "status", "--venue", "CVPR", "--years", "2024"]), 0)
            self.assertEqual(cli.main(["atlas", "transfer", "--abstraction", "optimal transport matching",
                                       "--not-domain", "medical"]), 0)
            self.assertEqual(cli.main(["atlas", "gaps", "--domain", "medical", "--min-tier", "highlight"]), 0)
            self.assertEqual(cli.main(["atlas", "note", "1", "好", "--rating", "4"]), 0)
            self.assertEqual(cli.main(["atlas", "card", "1"]), 0)
            self.assertEqual(cli.main(["atlas", "digest", "packet", "--n", "2"]), 0)
            self.assertEqual(cli.main(["atlas", "plan"]), 0)
        out = buf.getvalue()
        self.assertIn("CVPR 2024", out)
        self.assertIn("A1", out)
        self.assertIn("WR-001", out)
        self.assertEqual(cli.main(["atlas", "show", "424242"]), 2)


class WebResearchTest(ProjectCase):
    def setUp(self):
        super().setUp()
        os.environ["RH_ATLAS_HOME"] = str(self.tmp / "atlas")
        os.environ["RH_CARDS_HOME"] = str(self.tmp / "cards")
        os.environ["RH_LIT_CACHE"] = str(self.tmp / "litcache")

    def test_build_excludes_private_context_and_keeps_contract(self):
        from rh.util import read_doc, write_doc

        pm = self.project / "research" / "project.md"
        meta, body = read_doc(pm)
        meta.update({"advisor_requirements": "老师要做肝脏 CT", "compute": "2×4090", "rough_idea": "小病灶总漏检"})
        write_doc(pm, meta, body)
        notes.add(self.project, "我怀疑是下采样把小病灶抹掉了", "question")
        r = webresearch.build(self.project, "survey", "肝脏小病灶分割")
        packet = (self.project / r["packet"]).read_text(encoding="utf-8")
        for s in ("老师要做肝脏 CT", "2×4090", "小病灶总漏检", "下采样把小病灶抹掉", "read_priority"):
            self.assertNotIn(s, packet)
        for s in ("肝脏小病灶分割", "```paper", "绝不编造论文", "检索范围", "practice", "反例"):
            self.assertIn(s, packet)
        full = (self.project / r["full"]).read_text(encoding="utf-8")
        self.assertTrue(full.startswith("请按下方任务说明"))
        self.assertNotIn("上传的附件", full)
        self.assertIn("人类信使", (self.project / r["dir"] / "README.md").read_text(encoding="utf-8"))
        r2 = webresearch.build(self.project, "honors", "补全", venues=["MICCAI"], years="2023")
        self.assertIn("venue,year,tier,title,url", (self.project / r2["packet"]).read_text(encoding="utf-8"))
        self.assertEqual(r2["id"], "WR-002")

    def test_parse_reply(self):
        parsed = webresearch.parse_reply(REPLY)
        ps = parsed["papers"]
        self.assertEqual(len(ps), 2)  # the "…" placeholder block is dropped
        self.assertEqual(ps[0]["year"], 2009)
        self.assertNotIn("arxiv", ps[0])  # "unknown" is dropped
        self.assertIn("第二行续写", ps[0]["mechanism"])
        self.assertEqual(ps[0]["read_priority"], "must-read")
        csvr = webresearch.parse_reply("x\n```csv\nvenue,year,tier,title,url\nMICCAI,2023,oral,A Paper,u\n```\n")
        self.assertEqual(csvr["rows"][0]["tier"], "oral")

    def test_full_loop_save_ingest_reading_list_followup(self):
        # Automatic extraction remains available for an explicit deep read.
        # New crossdomain packets have a separate, human-screened contract.
        r = webresearch.build(self.project, "deepread", "小目标与噪声")
        meta = webresearch.save_reply(self.project, r["id"], REPLY, via="dashboard")
        self.assertEqual(meta["parsed_papers"], 2)
        webresearch.save_reply(self.project, r["id"], REPLY + "\n补充", via="cli")
        self.assertTrue((self.project / r["dir"] / "reply.v2.md").is_file())  # first paste is kept
        oa = (FIXTURES / "lit" / "openalex.json").read_text(encoding="utf-8")
        empty_ax = '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'

        def web(url, headers, timeout):
            if "openalex" in url:
                return (200, oa) if "Haze" in url else (200, json.dumps({"results": []}))
            if "semanticscholar" in url:
                return 200, json.dumps({"data": []})
            return 200, empty_ax

        with mock.patch.object(http, "FETCH", web):
            out = webresearch.ingest(self.project, r["id"])
        self.assertEqual((out["verified"], out["unverified"]), (1, 1))
        self.assertEqual(len(out["cards_created"]), 1)
        rl = (self.project / "research" / "lit" / "READING_LIST.md").read_text(encoding="utf-8")
        self.assertIn("跨领域灵感", rl)
        self.assertIn("查无此文", rl)
        self.assertIn("Quantum Hyperbolic", (self.project / r["dir"] / "SUSPECTS.md").read_text(encoding="utf-8"))
        # the source found the paper but at another venue (TPAMI), so the "CVPR best paper" claim is not
        # confirmed and must not enter the shared atlas
        self.assertIsNone(out["atlas"])
        m = webresearch.mark(self.project, "single image haze removal", "read")
        self.assertEqual(m["state"], "read")
        self.assertIn("✅", (self.project / "research" / "lit" / "READING_LIST.md").read_text(encoding="utf-8"))
        fu = webresearch.followup(self.project, r["id"])
        self.assertIn("Quantum Hyperbolic", (self.project / fu["packet"]).read_text(encoding="utf-8"))

    def test_ingest_errors_are_actionable(self):
        from rh.util import RHError

        r = webresearch.build(self.project, "survey", "x")
        with self.assertRaisesRegex(RHError, "还没有回复"):
            webresearch.ingest(self.project, r["id"])
        webresearch.save_reply(self.project, r["id"], "只有文字，没有代码块")
        with self.assertRaisesRegex(RHError, "```paper"):
            webresearch.ingest(self.project, r["id"])

    def test_honors_reply_only_upgrades_official_base_rows(self):
        atlas_store.import_rows([{"venue": "MICCAI", "year": 2024, "title": "Best Thing", "tier": "accepted"},
                                 {"venue": "MICCAI", "year": 2024, "title": "Plain Thing", "tier": "accepted"}], "miccai")
        r = webresearch.build(self.project, "honors", "MICCAI 荣誉", venues=["MICCAI"], years="2023–2024")
        webresearch.save_reply(self.project, r["id"], "来源：…\n```csv\nvenue,year,tier,title,url\n"
                                                      "MICCAI,2024,award,Best Thing,u\nMICCAI,2024,oral,Invented Thing,u\n"
                                                      "MICCAI,2023,oral,Ghost Paper,u\n```\n")

        def web(url, headers, timeout):  # nothing exists anywhere → the empty-cell row cannot be verified
            if "openalex" in url:
                return 200, json.dumps({"results": []})
            if "semanticscholar" in url:
                return 200, json.dumps({"data": []})
            return 200, '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'

        with mock.patch.object(http, "FETCH", web):
            out = webresearch.ingest(self.project, r["id"])
        self.assertEqual(out["atlas"], {"matched": 1, "added": 0, "suspects": 2})
        with atlas_store.Atlas() as at:
            self.assertEqual(at.paper("Best Thing")["tier"], "award")
            self.assertIsNone(at.find("MICCAI", 2024, "Invented Thing"))
            self.assertIsNone(at.find("MICCAI", 2023, "Ghost Paper"))
        sus = (self.project / r["dir"] / "SUSPECTS.md").read_text(encoding="utf-8")
        self.assertIn("Invented Thing", sus)
        self.assertIn("Ghost Paper", sus)

    def test_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli.main(["web", "build", "--mode", "baselines", "--topic", "CT 去噪"]), 0)
            self.assertEqual(cli.main(["web", "list"]), 0)
            self.assertEqual(cli.main(["web", "show", "WR-001"]), 0)
        self.assertIn("WR-001", buf.getvalue())
        self.assertEqual(cli.main(["web", "ingest", "WR-404"]), 2)
