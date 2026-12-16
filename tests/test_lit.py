"""Literature: parsers on recorded fixtures, venue tiers, merge, logged search, coverage, verification."""
import json
import os
import re
from unittest import mock

from tests._util import FIXTURES, ProjectCase

from rh import records
from rh.gates import run_gate
from rh.lit import cli as lit_cli
from rh.lit import http
from rh.lit import search as SR
from rh.lit import sources as S
from rh.lit import venues as V
from rh.lit import verify as VF
from rh.util import RHError

LIT = FIXTURES / "lit"


def fx(name):
    return (LIT / name).read_text(encoding="utf-8")


class FakeWeb:
    """Route URLs to canned (status, body) answers; records every URL asked."""

    def __init__(self, routes):
        self.routes = routes
        self.urls = []

    def __call__(self, url, headers, timeout):
        self.urls.append(url)
        for pat, ans in self.routes:
            if re.search(pat, url):
                return ans(url) if callable(ans) else ans
        return 404, "{}"


class ParserTest(ProjectCase):
    init_project = False

    def test_arxiv(self):
        ps = S.parse_arxiv(fx("arxiv.xml"))
        self.assertEqual(len(ps), 2)
        self.assertEqual(ps[0]["arxiv_id"], "2105.10192")
        self.assertEqual(ps[0]["year"], 2021)
        self.assertEqual(ps[0]["authors"][0], "Qiyuan Liang")
        self.assertTrue(ps[0]["abstract"].startswith("In this paper"))

    def test_openalex(self):
        ps = S.parse_openalex(fx("openalex.json"))
        self.assertEqual(ps[0]["doi"], "10.1109/tpami.2010.168")
        self.assertIn("ccf-a", ps[0]["listed_in"])
        self.assertEqual(ps[0]["venue"], "IEEE Transactions on Pattern Analysis and Machine Intelligence")
        self.assertEqual(S._openalex_abstract({"world": [1], "hello": [0]}), "hello world")

    def test_openreview_decisions(self):
        ps = S.parse_openreview(fx("openreview.json"))
        self.assertEqual(ps[0]["venue"], "NeurIPS 2025 poster")
        self.assertTrue(ps[0]["url"].startswith("https://openreview.net/forum?id="))
        self.assertEqual(V.classify(ps[1]["venue"])["tier"], "not-accepted")  # desk-rejected submission

    def test_dblp_s2_crossref(self):
        d = S.parse_dblp(fx("dblp.json"))
        self.assertEqual(d[0]["authors"][0], "Kaiming He")  # disambiguation number stripped
        self.assertEqual(d[0]["title"], "Single Image Haze Removal Using Dark Channel Prior")
        self.assertEqual(d[1]["venue"], "arXiv")
        self.assertEqual(d[1]["arxiv_id"], "2105.10192")
        s2 = S.parse_s2(fx("s2.json"))
        self.assertEqual(s2[0]["doi"], "10.1109/cvpr.2009.5206515")
        self.assertEqual(s2[1]["arxiv_id"], "2105.10192")
        cr = S.parse_crossref(fx("crossref.json"))
        self.assertEqual(cr[0]["year"], 2011)
        self.assertEqual(cr[0]["authors"][0], "Kaiming He")

    def test_normalizers(self):
        self.assertEqual(S.norm_doi("https://doi.org/10.1109/ABC"), "10.1109/abc")
        self.assertEqual(S.norm_arxiv("arXiv:2105.10192v3"), "2105.10192")
        self.assertEqual(S.norm_arxiv("https://arxiv.org/pdf/2105.10192v1.pdf"), "2105.10192")


class VenueTest(ProjectCase):
    init_project = False

    def test_tiers(self):
        cases = {
            "Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)": ("top", "CVPR"),
            "2021 IEEE/CVF Conference on Computer Vision and Pattern Recognition Workshops (CVPRW)": ("workshop", None),
            "Pattern Recognition": ("other", None),
            "Asian Conference on Computer Vision": ("other", None),
            "International Conference on Machine Learning and Applications": ("other", None),
            "Medical Image Computing and Computer Assisted Intervention – MICCAI 2023": ("top", "MICCAI"),
            "2024 IEEE International Conference on Bioinformatics and Biomedicine (BIBM)": ("top", "BIBM"),
            "IEEE Transactions on Medical Imaging": ("top", "TMI"),
            "ICLR 2027 Conference Submission": ("not-accepted", None),
            "arXiv": ("preprint", None),
        }
        for venue, (tier, top) in cases.items():
            c = V.classify(venue)
            self.assertEqual((c["tier"], c["top"]), (tier, top), venue)

    def test_awards_and_ccf(self):
        self.assertEqual(V.classify("ICLR 2025 Oral")["award"], "oral")
        self.assertEqual(V.classify("NeurIPS 2024 spotlight")["award"], "spotlight")
        self.assertIsNone(V.classify("Oral Oncology")["award"])
        c = V.classify("arXiv", extra_text="Accepted to CVPR 2024 as an Oral")
        self.assertEqual((c["tier"], c["claimed"], c["award"]), ("preprint", "CVPR", "oral"))
        self.assertEqual(V.classify("Some Journal", listed_in=["ccf-b"])["ccf"], "CCF-B")
        with mock.patch.dict(os.environ, {"RH_TOP_VENUES": r"\bMIDL\b"}):
            self.assertEqual(V.classify("MIDL 2024")["tier"], "top")


class MergeTest(ProjectCase):
    init_project = False

    def test_merge_dedupes_across_sources(self):
        res = [{"query": "q", "papers": S.parse_dblp(fx("dblp.json"))},
               {"query": "q", "papers": S.parse_s2(fx("s2.json"))},
               {"query": "q", "papers": S.parse_arxiv(fx("arxiv.xml"))}]
        merged = SR.merge(res)
        titles = [m["title"] for m in merged]
        self.assertEqual(len(titles), len(set(t.lower() for t in titles)))
        pyr = next(m for m in merged if m["title"].startswith("Pyramid"))
        self.assertEqual(set(pyr["sources"]), {"dblp", "s2", "arxiv"})
        dcp = next(m for m in merged if m["title"].startswith("Single Image Haze"))
        self.assertEqual(dcp["top"], "CVPR")
        self.assertEqual(merged[0]["n"], 1)


def _web():
    return FakeWeb([
        (r"export\.arxiv\.org", (200, fx("arxiv.xml"))),
        (r"api\.openalex\.org", (200, fx("openalex.json"))),
        (r"api\.semanticscholar\.org", (429, '{"message":"Too Many Requests"}')),
        (r"dblp\.org", (200, fx("dblp_challenge.html"))),
        (r"openreview\.net", (200, fx("openreview.json"))),
        (r"api\.crossref\.org", (403, "Forbidden")),
    ])


class SearchTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.web = _web()
        self.p = mock.patch.object(http, "FETCH", self.web)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        super().tearDown()

    def test_search_writes_log_and_reports_source_failures(self):
        res = SR.run_search(self.project, "same-track", ["dark channel prior"],
                            ["arxiv", "openalex", "s2", "dblp", "openreview"], limit=5)
        self.assertEqual(res["id"], "L001")
        d = self.project / res["dir"]
        self.assertTrue((d / "log.md").is_file() and (d / "results.jsonl").is_file())
        st = res["source_status"]
        self.assertEqual(st["s2"], {"rate_limited": 1})
        self.assertEqual(st["dblp"], {"blocked": 1})  # HTML challenge is not parsed as results
        self.assertTrue(any("S2_API_KEY" in w for w in res["warnings"]))
        self.assertNotIn("mailto", " ".join(self.web.urls))  # no personal contact unless opted in
        lines = (d / "results.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), res["n_results"])

    def test_cross_domain_requires_abstraction_and_flags_jargon(self):
        with self.assertRaisesRegex(RHError, "abstraction"):
            SR.run_search(self.project, "cross-domain", ["x"], ["arxiv"])
        from rh.util import read_doc, write_doc

        pm = self.project / "research" / "project.md"
        meta, body = read_doc(pm)
        meta["domain"] = "medical-imaging"
        write_doc(pm, meta, body)
        res = SR.run_search(self.project, "cross-domain", ["medical-imaging sparse support"], ["arxiv"],
                            abstraction="在强噪声下估计稀疏支撑集")
        self.assertTrue(any("术语" in w for w in res["warnings"]))

    def test_pick_and_coverage(self):
        a = SR.run_search(self.project, "same-track", ["dark channel prior"], ["arxiv", "openalex"])
        rep = SR.coverage(self.project)
        self.assertFalse(rep.passed)
        with self.assertRaisesRegex(RHError, "why"):
            SR.pick(self.project, a["id"], [1], None)
        SR.pick(self.project, a["id"], [1, 2], "同样利用统计先验求解病态逆问题", done=True)
        body = (self.project / a["dir"] / "log.md").read_text(encoding="utf-8")
        self.assertIn("同样利用统计先验", body)
        SR.run_search(self.project, "failure", ["haze residual in sky regions"], ["openalex"], obs=["OBS-001"])
        SR.run_search(self.project, "cross-domain", ["minimum statistics prior inverse problem"], ["arxiv"],
                      abstraction="用局部极小统计量构造病态逆问题的先验")
        rep = SR.coverage(self.project)
        self.assertTrue(rep.passed, rep.items)
        self.assertTrue(any(i["level"] == "WARN" and "抽象" in i["msg"] for i in rep.items))

    def test_cli_search_check(self):
        self.assertEqual(lit_cli.main(["search", "--route", "same-track", "-q", "dark channel", "--sources",
                                       "arxiv,openalex", "--json"]), 0)
        self.assertEqual(lit_cli.main(["check"]), 1)

    def test_pursue_blocked_by_lazy_search(self):
        oid, _ = records.create(self.project, "obs", "小病灶漏检", {"systematic": True})
        hid, _ = records.create(self.project, "hyp", "下采样抹掉小目标", {"status": "supported"})
        lit = SR.run_search(self.project, "same-track", ["small lesion"], ["arxiv", "openalex"])
        long = "这是一段足够长的描述用于通过门禁"
        iid, _ = records.create(self.project, "idea", "尺度感知", {
            "pain": [oid], "grounded_by": [hid], "assumption": long, "mechanism": long, "abstraction": long,
            "why_naive_fails": long, "transferable_insight": long, "lit_logs": [lit["id"]], "verdict": "PURSUE"})
        rep = run_gate(self.project, "idea", iid)
        self.assertFalse(rep.passed)
        self.assertTrue(any("检索覆盖" in i["msg"] and i["level"] == "FAIL" for i in rep.items))


class VerifyTest(ProjectCase):
    init_project = False

    def _run(self, web, papers):
        with mock.patch.object(http, "FETCH", web):
            return VF.verify_many(papers, use_cache=False)

    def test_arxiv_id_verified_and_mismatch_flagged(self):
        web = FakeWeb([(r"id_list=2105\.10192", (200, fx("arxiv.xml")))])
        rep = self._run(web, [{"arxiv_id": "2105.10192", "title": "Pyramid Fusion Dark Channel Prior for Single Image Dehazing"},
                              {"arxiv_id": "2105.10192", "title": "Totally unrelated invented title about cats"}])
        self.assertEqual([r["status"] for r in rep["papers"]], ["verified", "unverified"])
        self.assertEqual(rep["papers"][1]["reason"], "arxiv_id_title_mismatch")

    def test_doi_falls_back_to_openalex_when_crossref_refuses(self):
        oa_one = json.dumps(json.loads(fx("openalex.json"))["results"][0])
        web = FakeWeb([(r"api\.crossref\.org", (403, "Forbidden")), (r"openalex\.org/works/doi:", (200, oa_one))])
        rep = self._run(web, [{"doi": "10.1109/tpami.2010.168"}])
        self.assertEqual(rep["papers"][0]["status"], "verified")
        self.assertEqual(rep["papers"][0]["method"], "openalex-doi")

    def test_refusal_and_transient_are_pending_not_fake(self):
        web = FakeWeb([(r".", (429, "slow down"))])
        rep = self._run(web, [{"title": "Some Real Paper We Cannot Reach"}])
        self.assertEqual(rep["papers"][0]["status"], "verify_pending")
        self.assertEqual(rep["verdict"], "WARN")

    def test_two_definitive_misses_mean_unverified(self):
        empty_oa = json.dumps({"results": []})
        empty_ax = '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'
        web = FakeWeb([(r"openalex", (200, empty_oa)), (r"semanticscholar", (429, "")), (r"arxiv", (200, empty_ax))])
        rep = self._run(web, [{"title": "Quantum Hyperbolic Lesion Transformers"}])
        self.assertEqual(rep["papers"][0]["status"], "unverified")
        self.assertEqual(rep["verdict"], "BLOCKED")

    def test_title_match_with_venue_check(self):
        web = FakeWeb([(r"openalex", (200, fx("openalex.json")))])
        rep = self._run(web, [{"title": "Single image haze removal using dark channel prior", "venue": "ICCV"}])
        r = rep["papers"][0]
        self.assertEqual(r["status"], "verified")
        self.assertTrue(any("venue_unconfirmed" in w for w in r["warnings"]))

    def test_bib_input(self):
        bib = """@inproceedings{he2009,
  title = {Single Image Haze Removal Using {Dark Channel Prior}},
  booktitle = {CVPR},
  year = {2009},
  doi = {10.1109/CVPR.2009.5206515}
}
@article{liang2021,
  title = "Pyramid Fusion Dark Channel Prior",
  journal = {arXiv preprint},
  eprint = {2105.10192},
  archivePrefix = {arXiv},
  year = 2021
}
"""
        ps = lit_cli.parse_bib(bib)
        self.assertEqual(ps[0]["title"], "Single Image Haze Removal Using Dark Channel Prior")
        self.assertEqual(ps[0]["doi"], "10.1109/CVPR.2009.5206515")
        self.assertEqual(ps[1]["arxiv_id"], "2105.10192")
        self.assertEqual(ps[1]["year"], 2021)
