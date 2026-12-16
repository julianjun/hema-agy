"""The rule files and skills are part of the tool: keep them small, consistent and loadable."""
import re
import unittest

from lab.core import DEFAULT_CONFIG, TOOL_ROOT, read_md, read_text

RULE_LIMIT = 20_000          # agy truncates single rule files above ~24,000 bytes; keep headroom
CODEX_LIMIT = 32 * 1024      # Codex project_doc_max_bytes default


class RuleFilesTest(unittest.TestCase):
    def test_sizes(self):
        for name in ("AGENTS.md", "GEMINI.md"):
            size = len((TOOL_ROOT / name).read_bytes())
            self.assertLess(size, RULE_LIMIT, "%s is %d bytes" % (name, size))
        self.assertLess(len((TOOL_ROOT / "AGENTS.md").read_bytes()), CODEX_LIMIT)

    def test_skills_are_loadable(self):
        skills = sorted((TOOL_ROOT / ".agents" / "skills").iterdir())
        names = {d.name for d in skills if d.is_dir()}
        self.assertEqual(names, {"lab-plan", "lab-review", "lab-search", "lab-run", "lab-results", "lab-check",
                                 "lab-data", "lab-idea"})
        for d in skills:
            meta, body = read_md(d / "SKILL.md")
            self.assertEqual(meta.get("name"), d.name, d)
            self.assertTrue(10 < len(meta.get("description", "")) < 1024, d)
            self.assertLess(len((d / "SKILL.md").read_bytes()), RULE_LIMIT, d)
            self.assertTrue(body.strip())

    def test_every_skill_named_in_agents_exists(self):
        text = read_text(TOOL_ROOT / "AGENTS.md")
        for name in set(re.findall(r"`(lab-[a-z]+)`", text)):
            self.assertTrue((TOOL_ROOT / ".agents" / "skills" / name / "SKILL.md").is_file(), name)

    def test_referenced_files_exist(self):
        pat = re.compile(r"`((?:guides|tools|toolkit|lab)/[A-Za-z0-9_./-]+\.(?:md|py))`")
        sources = [TOOL_ROOT / "AGENTS.md", TOOL_ROOT / "GEMINI.md", TOOL_ROOT / "README.md"]
        sources += list((TOOL_ROOT / ".agents" / "skills").glob("*/SKILL.md"))
        sources += list((TOOL_ROOT / "guides").glob("*.md"))
        for src in sources:
            for ref in pat.findall(read_text(src)):
                self.assertTrue((TOOL_ROOT / ref).exists(), "%s mentions missing %s" % (src.name, ref))

    def test_lab_commands_in_rules_exist(self):
        from lab.cli import build
        parser = build()
        known = set(parser._subparsers._group_actions[0].choices)  # noqa: SLF001
        sources = [TOOL_ROOT / "AGENTS.md", TOOL_ROOT / "GEMINI.md", TOOL_ROOT / "README.md"]
        sources += list((TOOL_ROOT / ".agents" / "skills").glob("*/SKILL.md"))
        for src in sources:
            for cmd in re.findall(r"(?:\./bin/)?\blab ([a-z]+)\b", read_text(src)):
                if cmd in ("is", "the"):
                    continue
                self.assertIn(cmd, known, "%s uses unknown command `lab %s`" % (src.name, cmd))

    def test_carbon_is_never_a_default(self):
        for cli in ("gemini", "codex"):
            for job, prof in DEFAULT_CONFIG[cli].items():
                if isinstance(prof, dict):
                    self.assertNotIn("carbon", str(prof).lower(), (cli, job))
        self.assertIn("carbon", DEFAULT_CONFIG["gemini"]["forbidden_models"])


if __name__ == "__main__":
    unittest.main()
