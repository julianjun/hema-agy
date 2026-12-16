"""Method cards (CRUD, dedupe, BM25 search, link) and the deep-research pack."""
import json
import os
from pathlib import Path
from unittest import mock

from tests._util import FIXTURES, ProjectCase

from rh import cards, drpack, records
from rh.lit import http
from rh.util import RHError, read_doc, read_json

LONG = {
    "pain": "雾图透射率不可观测，单图去雾是病态问题",
    "assumption": "此前方法假设需要多张图像或额外的深度信息",
    "mechanism": "统计先验：无雾图局部窗口内某通道最小值趋近于零，由此反解透射率",
    "boundary": "大面积天空或与大气光颜色相近的物体上先验失效",
    "transferable": "用大样本统计规律构造先验替代学习，可迁移到其他病态逆问题",
    "repro": "4 分：算法简单、开源实现多，导向滤波版本与论文一致",
}


class CardsTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.home = self.tmp / "cards-home"
        os.environ["RH_CARDS_HOME"] = str(self.home)

    def test_add_fill_complete_and_dedupe(self):
        slug, path, created = cards.add("Single Image Haze Removal Using Dark Channel Prior", ["Kaiming He"], 2009,
                                        "CVPR", doi="10.1109/CVPR.2009.5206515")
        self.assertTrue(created)
        self.assertEqual(slug, "he2009-single-image-haze-removal")
        self.assertEqual(read_doc(path)[0]["status"], "draft")
        again, _, created2 = cards.add("Single image haze removal using dark channel prior.", ["K. He"], 2009)
        self.assertFalse(created2)
        self.assertEqual(again, slug)
        by_doi, _, c3 = cards.add("Different Title", doi="https://doi.org/10.1109/cvpr.2009.5206515")
        self.assertFalse(c3)
        r = cards.fill(slug, LONG, {"repro_score": 4})
        self.assertEqual(r["status"], "complete")
        meta, body = read_doc(path)
        self.assertEqual(meta["repro_score"], 4)
        self.assertIn("局部窗口内某通道最小值", cards.parse_sections(body)["mechanism"])
        cards.add("Single Image Haze Removal Using Dark Channel Prior", force=True)
        self.assertEqual(len(cards.dedupe()), 1)

    def test_search_ranks_by_content_including_cjk(self):
        a, _, _ = cards.add("Single Image Haze Removal Using Dark Channel Prior", ["Kaiming He"], 2009, fields=LONG,
                            abstraction_tags=["统计先验"])
        b, _, _ = cards.add("Focal Loss for Dense Object Detection", ["Tsung-Yi Lin"], 2017,
                            fields={"mechanism": "按难易度重加权交叉熵，抑制大量简单负样本主导梯度"})
        hits = cards.search("最小值 先验 透射率")
        self.assertEqual(hits[0]["slug"], a)
        hits = cards.search("class imbalance easy negatives reweight 简单负样本")
        self.assertEqual(hits[0]["slug"], b)
        self.assertEqual([h["slug"] for h in cards.search("统计先验", tag="统计先验")], [a])
        self.assertTrue((self.home / "index.json").is_file())

    def test_link_and_gate_reference(self):
        slug, _, _ = cards.add("Some Paper Title Here", ["A B"], 2020)
        cards.link(slug, self.project, "启发了 H001")
        links = read_json(self.project / "research" / "lit" / "cards.json")
        self.assertEqual(links[0]["id"], "CARD:%s" % slug)
        from rh.gates import _exists

        self.assertTrue(_exists(self.project, "CARD:%s" % slug))
        self.assertFalse(_exists(self.project, "CARD:nope"))

    def test_cli(self):
        self.assertEqual(cards.main(["add", "--title", "Attention Is All You Need", "--authors", "Ashish Vaswani",
                                     "--year", "2017", "--mechanism", "用缩放点积注意力替代循环结构建模全局依赖关系"]), 0)
        self.assertEqual(cards.main(["search", "注意力 全局依赖", "--json"]), 0)
        self.assertEqual(cards.main(["lint"]), 0)
        self.assertEqual(cards.main(["show", "nope"]), 2)


class DrPackTest(ProjectCase):
    def setUp(self):
        super().setUp()
        os.environ["RH_CARDS_HOME"] = str(self.tmp / "cards-home")

    def test_build_brief_contains_evidence_and_contract(self):
        oid, _ = records.create(self.project, "obs", "小病灶 Dice 系统性偏低",
                                {"systematic": True, "slice": "lesion<5mm", "metric": "dice", "effect": "-0.31"})
        hid, _ = records.create(self.project, "hyp", "下采样抹掉小目标",
                                {"statement": "stride-16 下采样使 <5mm 病灶在特征图上不足 1 个像素"})
        r = drpack.build(self.project, "小病灶分割", question="为何下采样后小病灶消失")
        brief = (self.project / r["brief"]).read_text(encoding="utf-8")
        for needle in (oid, "lesion<5mm", hid, "跨域抽象路线", "绝不编造论文", "```jsonl", "mechanism_abstraction"):
            self.assertIn(needle, brief)
        self.assertEqual(r["id"], "DR-001")

    def test_extract_papers_skips_template_line(self):
        rep = """text
```jsonl
{"title": "...", "route": "same-track|failure|cross-domain"}
{"title": "Real Paper", "route": "failure", "year": 2023}
not json
```
"""
        ps = drpack.extract_papers(rep)
        self.assertEqual([p["title"] for p in ps], ["Real Paper"])

    def test_ingest_verifies_and_only_cards_verified(self):
        r = drpack.build(self.project, "去雾")
        report = self.tmp / "report.md"
        report.write_text("""# 报告
```jsonl
{"title": "Single Image Haze Removal Using Dark Channel Prior", "year": 2010, "route": "cross-domain", "why_relevant": "统计先验", "mechanism_abstraction": "局部最小值统计"}
{"title": "Quantum Hyperbolic Lesion Transformers", "year": 2024, "venue": "CVPR", "route": "same-track"}
```
""", encoding="utf-8")
        oa = (FIXTURES / "lit" / "openalex.json").read_text(encoding="utf-8")
        empty_ax = '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'

        def web(url, headers, timeout):
            if "openalex" in url:
                return (200, oa) if "Haze" in url else (200, json.dumps({"results": []}))
            if "semanticscholar" in url:
                return 200, json.dumps({"data": []})
            return 200, empty_ax

        with mock.patch.object(http, "FETCH", web):
            out = drpack.ingest(self.project, r["id"], report)
        self.assertEqual((out["verified"], out["unverified"]), (1, 1))
        self.assertEqual(out["verdict"], "BLOCKED")
        self.assertEqual(len(out["cards_created"]), 1)
        sus = (self.project / out["dir"] / "SUSPECTS.md").read_text(encoding="utf-8")
        self.assertIn("Quantum Hyperbolic", sus)
        card = cards.card_path(out["cards_created"][0]).read_text(encoding="utf-8")
        self.assertIn("待读原文确认", card)
        self.assertTrue((self.project / out["dir"] / "report.md").is_file())

    def test_ingest_without_jsonl_fails_clearly(self):
        r = drpack.build(self.project, "x")
        rep = self.tmp / "r.md"
        rep.write_text("no list here", encoding="utf-8")
        with self.assertRaisesRegex(RHError, "jsonl"):
            drpack.ingest(self.project, r["id"], rep)
