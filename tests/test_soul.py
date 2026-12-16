"""Guards for docs/DESIGN_SOUL.md. A failure here usually means a principle was broken, not that the test is stale.

Read docs/DESIGN_SOUL.md before "fixing" one of these tests.
"""
import json
import re
import unittest
from pathlib import Path

from tests._util import ROOT

from rh import findings, playbook, records
from rh.lit import venues

GENERAL_SUFFIXES = {".py", ".md", ".json", ".html", ".js", ".css", ".txt", ".toml", ".yaml", ".yml", ".mmd"}
SKIP_PARTS = {".git", "packs", "__pycache__", "images", "node_modules", "fixtures"}
PACK_PATH = re.compile(r"packs/[A-Za-z0-9_.\-]+")  # naming where a pack lives is not leaking its content


def _general_files():
    for f in ROOT.rglob("*"):
        rel = f.relative_to(ROOT)
        if f.is_file() and f.suffix in GENERAL_SUFFIXES and not (set(rel.parts) & SKIP_PARTS):
            yield rel, f


class GeneralVsDomainTest(unittest.TestCase):
    """⑩ Everything outside packs/ must work for any CV/ML project; domain words live only in packs."""

    def test_general_layers_carry_no_domain_terms(self):
        terms = sorted({t for m in playbook.pack_manifests() for t in (m.get("leak_terms") or [])})
        self.assertTrue(terms, "domain packs must declare leak_terms")
        leaks = {}
        for rel, f in _general_files():
            text = PACK_PATH.sub("", f.read_text(encoding="utf-8", errors="ignore"))
            hit = playbook.find_leaks(text, terms)
            if hit:
                leaks[str(rel)] = hit[:6]
        self.assertEqual(leaks, {}, "domain terms belong in packs/<name>/ (docs/DESIGN_SOUL.md ⑩)")

    def test_every_pack_is_self_describing(self):
        for m in playbook.pack_manifests():
            d = Path(m["_dir"])
            self.assertTrue((d / "README.md").is_file(), d)
            for dep in m.get("depends_on") or []:
                playbook.pack(dep)  # raises if a dependency is missing


class SoulDocTest(unittest.TestCase):
    def test_ten_principles_and_their_guards_exist(self):
        soul = (ROOT / "docs" / "DESIGN_SOUL.md").read_text(encoding="utf-8")
        for mark in "①②③④⑤⑥⑦⑧⑨⑩":
            self.assertIn("### " + mark, soul)
        for path in ("docs/UI_RULES.md", "tests/test_soul.py", "config/venues.json"):
            self.assertIn(path, soul)
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertTrue((ROOT / "playbook" / "README.md").is_file())

    def test_agents_block_teaches_the_funnel(self):
        block = (ROOT / "rh" / "templates" / "agents_block.md").read_text(encoding="utf-8")
        for needle in ("research/CONSTRAINTS.md", "research/HUMAN_FOCUS.md", "发现不带下一步", "rh lit triage ai",
                       "borrowed_from", "packs/", "rh playbook search", "--expect"):
            self.assertIn(needle, block)

    def test_skills_route_through_the_funnel(self):
        skill = lambda n: (ROOT / "skills" / n / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("explore", skill("research-copilot"))
        self.assertIn("pain-gate", skill("research-copilot"))
        self.assertIn("borrowed_from", skill("method-design"))
        self.assertIn("rh gate pain", skill("method-design"))
        self.assertIn("--known", skill("web-research"))
        self.assertIn("rh lit triage ai", skill("web-research"))
        self.assertIn("rh lit triage ai", skill("lit-scout"))


class NoNextStepTest(unittest.TestCase):
    """⑧ The AI reports what it saw; deciding what to do next is the researcher's."""

    def test_finding_and_pain_templates_have_no_next_step(self):
        for kind in ("finding", "pain"):
            tpl = json.dumps(records.KINDS[kind], ensure_ascii=False)
            for word in ("下一步", "建议", "next step"):
                self.assertNotIn(word, tpl, kind)

    def test_dashboard_cards_render_no_next_step(self):
        page = (ROOT / "rh" / "dashboard" / "static" / "index.html").read_text(encoding="utf-8")
        start, end = page.index("async function curate("), page.index("const LOADERS")
        cards = page[start:end]
        for word in ("下一步", "建议", "推荐"):
            self.assertNotIn(word, cards)
        self.assertIn('"/api/curate"', cards)  # curation goes only through the guarded write channel
        for op in ("star", "dismiss", "note", "promote", "judge", "restore"):
            self.assertIn('"%s"' % op, cards)

    def test_server_strips_next_step_fields(self):
        src = (ROOT / "rh" / "dashboard" / "server.py").read_text(encoding="utf-8")
        self.assertIn("findings.NO_NEXT", src)


class BorrowWhitelistTest(unittest.TestCase):
    """⑦ Methods are borrowed only from top venues, with big-lab technical reports as the one exception."""

    def test_core_venues_pass_and_others_do_not(self):
        for v in ("CVPR 2023", "ICCV", "ECCV", "NeurIPS", "ICLR", "ICML", "AAAI", "MICCAI 2024",
                  "Medical Image Analysis", "TPAMI", "Nature Machine Intelligence"):
            self.assertTrue(venues.borrow_check(v)["ok"], v)
        for v in ("Scientific Reports", "Diagnostics", "CVPR Workshop", "Findings of EMNLP", ""):
            self.assertFalse(venues.borrow_check(v)["ok"], v)
        self.assertTrue(venues.borrow_check("", lab="Google DeepMind")["ok"])
        self.assertFalse(venues.borrow_check("", lab="Unknown Startup")["ok"])


class PlaybookSeedTest(unittest.TestCase):
    """② Exploration needs many angles: the seed library must keep at least ten lens families."""

    def test_seed_has_enough_lens_families(self):
        fams = playbook.lenses(None)
        self.assertGreaterEqual(len(fams), 10, sorted(fams))
        self.assertEqual(playbook.lint(None, ("seed",)), [])


if __name__ == "__main__":
    unittest.main()
