"""Skills: structure, size budget, and that every `rh …` command they show actually parses."""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import re
import shlex
import tempfile
import unittest
from pathlib import Path

from rh import bridges, cards, cli, constraints, consult, drpack, findings, gradients, hub, looks, notes, playbook, relay, timeline, webresearch
from rh.atlas import cli as atlas_cli
from rh.lit import cli as lit_cli
from rh.yamlish import load as yaml_loads

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
EXPECTED = {"explore", "pain-gate", "research-copilot", "web-research", "venue-atlas", "baseline-scout", "baseline-audit", "diagnose-failures",
            "probe-loop", "lit-scout", "method-cards", "idea-gate", "collision-rescue", "method-design", "exp-ledger"}


def est_tokens(text: str) -> int:
    """Conservative estimate: one token per CJK char, ~3.5 chars per token otherwise."""
    cjk = sum(1 for c in text if "一" <= c <= "鿿" or "　" <= c <= "〿" or "＀" <= c <= "￯")
    return int(cjk + (len(text) - cjk) / 3.5)


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise AssertionError("missing frontmatter")
    return yaml_loads(m.group(1))


def rh_commands(text: str):
    """Yield `rh …` command lines from fenced code blocks (backslash continuations joined)."""
    for block in re.findall(r"```(?:bash|sh)?\n(.*?)```", text, re.S):
        joined = re.sub(r"\\\n\s*", " ", block)
        for line in joined.splitlines():
            line = line.strip()
            if line.startswith("rh "):
                yield line


def parse_rh(line: str) -> str:
    """Return '' if the command parses with the real argparse definitions, else the error text."""
    toks = shlex.split(line, comments=True)
    if "…" in toks:  # elided example ("rh decide new … --related I001")
        return ""
    cmd, rest = toks[1], toks[2:]
    parsers = {"lit": lit_cli.build_parser, "cards": cards.build_parser, "drpack": drpack.build_parser,
               "call": bridges.build_parser, "web": webresearch.build_parser, "atlas": atlas_cli.build_parser,
               "note": notes.build_parser, "direction": lambda: notes.build_parser(True),
               "timeline": timeline.build_parser, "constraint": constraints.build_parser,
               "finding": lambda: findings.build_parser("finding"), "pain": lambda: findings.build_parser("pain"),
               "playbook": playbook.build_parser, "consult": consult.build_parser, "look": looks.build_parser,
               "gradient": gradients.build_parser, "relay": relay.build_parser, "hub": hub.build_parser}
    if cmd in ("dash", "doctor"):
        return ""
    if cmd == "pack":
        return "" if rest and rest[0] in ("list", "show", "apply", "applied") else "bad pack action"
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            if cmd in parsers:
                parsers[cmd]().parse_args(rest)
            else:
                cli.build_parser().parse_args(toks[1:])
    except SystemExit as exc:
        if exc.code not in (0, None):
            return err.getvalue().strip().splitlines()[-1] if err.getvalue().strip() else "exit %s" % exc.code
    return ""


def load_script(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SkillStructureTest(unittest.TestCase):
    def test_expected_skill_set(self):
        found = {p.parent.name for p in SKILLS.glob("*/SKILL.md")}
        self.assertEqual(found, EXPECTED)

    def test_each_skill(self):
        for skill_md in sorted(SKILLS.glob("*/SKILL.md")):
            with self.subTest(skill=skill_md.parent.name):
                text = skill_md.read_text(encoding="utf-8")
                fm = frontmatter(text)
                self.assertEqual(fm.get("name"), skill_md.parent.name)
                desc = str(fm.get("description") or "")
                self.assertTrue(60 <= len(desc) <= 1024, "description length %d" % len(desc))
                self.assertLessEqual(text.count("\n"), 400)
                self.assertLess(est_tokens(text), 4500)
                for p in [skill_md] + list(skill_md.parent.rglob("*.md")):
                    self.assertNotIn("../", p.read_text(encoding="utf-8"), "%s uses ../" % p)
                for ref in re.findall(r"(?<![\w/.-])(references/[\w.-]+\.md)", text):
                    self.assertTrue((skill_md.parent / ref).is_file(), "missing %s" % ref)
                for scr in re.findall(r"\$SKILL_DIR/((?:scripts|references)/[\w./-]+)", text):
                    self.assertTrue((skill_md.parent / scr).is_file(), "missing %s" % scr)

    def test_rh_commands_in_skills_parse(self):
        checked = 0
        for md in sorted(SKILLS.rglob("*.md")):
            for line in rh_commands(md.read_text(encoding="utf-8")):
                checked += 1
                with self.subTest(file=str(md.relative_to(ROOT)), cmd=line[:80]):
                    self.assertEqual(parse_rh(line), "")
        self.assertGreater(checked, 40)

    def test_no_hardcoded_model_ids(self):
        pat = re.compile(r"\b(gpt-\d|gemini-\d|claude-(?:opus|sonnet|haiku|fable))", re.I)
        for md in SKILLS.rglob("*.md"):
            self.assertIsNone(pat.search(md.read_text(encoding="utf-8")), "model id hard-coded in %s" % md)


class SliceReportTest(unittest.TestCase):
    def setUp(self):
        self.mod = load_script(SKILLS / "diagnose-failures" / "scripts" / "slice_report.py")
        self.tmp = Path(tempfile.mkdtemp())

    def _write(self, name, penalty, vendor_penalty=None):
        p = self.tmp / ("%s.csv" % name)
        with p.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "dice", "vol", "vendor"])
            for i in range(120):
                vol = [0.5, 3, 12][i % 3]
                vendor = ["GE", "Siemens"][(i // 3) % 2]
                noise = ((i * 37) % 11 - 5) / 100.0
                d = 0.85 - (penalty if vol < 1 else 0) + noise - ((vendor_penalty or 0) if vendor == "GE" else 0)
                w.writerow(["c%03d" % i, round(d, 4), vol, vendor])
            w.writerow(["bad", "nan", 3, "GE"])
        return p

    def test_systematic_slice_and_suggestion(self):
        a, b, c = self._write("A", 0.3), self._write("B", 0.2, 0.1), self._write("C", 0.0)
        out = self.tmp / "r.md"
        js = self.tmp / "r.json"
        with contextlib.redirect_stdout(io.StringIO()):
            rc = self.mod.main(["--input", "A=%s" % a, "--input", "B=%s" % b, "--input", "C=%s" % c, "--metric", "dice",
                                "--by", "vol:bins=1,5", "--by", "vendor", "--exp", "A=EXP-003", "--boot", "200",
                                "--out", str(out), "--json", str(js)])
        self.assertEqual(rc, 0)
        rep = json.loads(js.read_text())
        self.assertEqual(rep["models"]["A"]["dropped"], 1)
        small = [s for s in rep["slices"] if s["attr"] == "vol" and s["value"] == "<1"][0]
        self.assertTrue(small["systematic"])
        self.assertEqual(sorted(small["worse_models"]), ["A", "B"])
        ge = [s for s in rep["slices"] if s["attr"] == "vendor" and s["value"] == "GE"][0]
        self.assertFalse(ge["systematic"])  # only B fails on GE
        self.assertEqual(len(rep["suggestions"]), 1)
        self.assertIn("--systematic", rep["suggestions"][0])
        self.assertIn("--exps EXP-003", rep["suggestions"][0])
        self.assertEqual(parse_rh(rep["suggestions"][0]), "")  # suggested command is valid
        self.assertIn("系统性", out.read_text(encoding="utf-8"))

    def test_lower_better_direction(self):
        mod = self.mod
        rows = {"A": [{"id": str(i), "hd95": 20.0 if i < 20 else 5.0 + (i % 5) * 0.1, "g": "s" if i < 20 else "l"}
                      for i in range(100)]}
        rep = mod.analyze(rows, "hd95", [mod.parse_by("g")], "id", True, 10, 0, 0, 0.1, 0.0)
        s = [x for x in rep["slices"] if x["value"] == "s"][0]
        self.assertEqual(s["worse_models"], ["A"])
        self.assertEqual(rep["direction"], "lower")


class CoverageMatrixTest(unittest.TestCase):
    def setUp(self):
        self.mod = load_script(SKILLS / "collision-rescue" / "scripts" / "coverage_matrix.py")

    def spec(self, cells):
        return {"columns": ["前提", "机制", "设定"],
                "rows": [{"name": "ours", "ours": True, "cells": {"前提": "yes", "机制": "yes", "设定": "yes"}},
                         {"name": "X 2025", "cells": cells}]}

    def test_full_cover_is_high_risk(self):
        ev = {"v": "yes", "evidence": "Sec 3"}
        res = self.mod.analyze(self.spec({"前提": ev, "机制": ev, "设定": ev}))
        self.assertEqual(res["risk"], "high")
        self.assertEqual(res["full_cover"], ["X 2025"])

    def test_unknown_is_not_unique_and_missing_evidence_warns(self):
        res = self.mod.analyze(self.spec({"前提": "yes", "机制": {"v": "no", "evidence": "Sec 4"}}))
        self.assertEqual(res["unique"], ["机制"])
        self.assertEqual(res["unconfirmed"], ["设定"])
        self.assertEqual(res["covered"], ["前提"])
        self.assertEqual(res["risk"], "low")
        self.assertEqual(len(res["warnings"]), 1)

    def test_strict_exit_code(self):
        tmp = Path(tempfile.mkdtemp()) / "m.json"
        tmp.write_text(json.dumps(self.spec({"前提": "yes"}), ensure_ascii=False), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.mod.main([str(tmp), "--strict"]), 1)
            self.assertEqual(self.mod.main([str(tmp)]), 0)


if __name__ == "__main__":
    unittest.main()
