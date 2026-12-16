"""`rh doctor` (with mock CLIs) and tools/install.sh (sandboxed HOME)."""
from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests._util import ROOT, ProjectCase
from rh import config, doctor

INSTALL = ROOT / "tools" / "install.sh"
SKILL_NAMES = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))


def levels(doc, section):
    return [i["level"] for i in doc.items if i["section"] == section]


class DoctorTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.home = self.tmp / "home"
        self.home.mkdir()
        os.environ["HOME"] = str(self.home)  # isolate skill-location scanning (restored by ProjectCase)
        self.install_mock("agy")
        self.install_mock("codex")

    def test_offline_checks_with_mock_clis(self):
        doc = doctor.run()
        self.assertFalse(doc.failed, doctor.render(doc))
        self.assertTrue(all(lv == doctor.PASS for lv in levels(doc, "cli")[:1]))
        brain = [i for i in doc.items if i["section"] == "tiers" and i["msg"].startswith("agy_brain")][0]
        self.assertEqual(brain["resolved_by"], "listing")
        self.assertTrue(any("看板自检" in i["msg"] and i["level"] == doctor.PASS for i in doc.items))
        self.assertTrue((self.project / ".research" / "doctor.json").is_file())
        self.assertEqual(self.mock_calls(), [])  # offline doctor never runs a model

    def test_old_codex_is_a_failure(self):
        os.environ["MOCK_CODEX_VERSION"] = "0.100.0"
        doc = doctor.run()
        self.assertTrue(any(i["section"] == "cli" and i["level"] == doctor.FAIL and "codex" in i["msg"] for i in doc.items))

    def test_live_handshake_passes_and_is_read_only(self):
        os.environ["MOCK_REPLY"] = doctor.HANDSHAKE
        doc = doctor.run(live=True, timeout=30)
        live = [i for i in doc.items if i["section"] == "live"]
        self.assertEqual(len(live), len(config.TIERS), doctor.render(doc))
        self.assertTrue(all(i["level"] == doctor.PASS for i in live), doctor.render(doc))
        calls = self.mock_calls()
        self.assertEqual(len(calls), len(config.TIERS))
        codex_calls = [c for c in calls if c["argv"][:1] == ["exec"]]
        self.assertTrue(all("read-only" in c["argv"] for c in codex_calls))
        agy_calls = [c for c in calls if c["argv"][:1] != ["exec"]]
        self.assertTrue(all("--mode" in c["argv"] or "--agent" in c["argv"] for c in agy_calls))
        hand = doctor.scratch_project() / ".research" / "handoffs"
        self.assertGreaterEqual(len(list(hand.iterdir())), len(config.TIERS))

    def test_live_flags_wrong_reply_and_writes(self):
        os.environ["MOCK_AGY_MODE"] = "write"  # agy writes a file during a read-only call
        doc = doctor.run(live=True, timeout=30)
        live = {i["msg"].split(" ")[0]: i for i in doc.items if i["section"] == "live"}
        self.assertEqual(live["agy_brain"]["level"], doctor.FAIL)
        self.assertIn("文件改动", live["agy_brain"]["msg"])
        self.assertEqual(live["codex_critic"]["level"], doctor.FAIL)  # reply lacks the handshake word

    def test_skill_link_health(self):
        d = self.project / ".agents" / "skills"
        d.mkdir(parents=True)
        os.symlink(ROOT / "skills" / "lit-scout", d / "lit-scout")
        os.symlink("/nowhere/exp-ledger", d / "exp-ledger")  # someone else's (broken) link
        (d / "probe-loop").mkdir()  # a user's own skill with the same name
        doc = doctor.run()
        msg = [i for i in doc.items if i["section"] == "skills" and ".agents/skills" in i["msg"]][0]
        self.assertEqual(msg["level"], doctor.WARN)
        self.assertIn("1/%d" % len(SKILL_NAMES), msg["msg"])
        self.assertIn("exp-ledger", msg["msg"])
        self.assertIn("probe-loop", msg["msg"])

    def test_cli_json_output(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = doctor.main(["--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out.getvalue())
        self.assertFalse(data["failed"])


@unittest.skipUnless(shutil.which("bash"), "bash required")
class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rh-install-"))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.proj = self.tmp / "proj"
        self.proj.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("RH_")}
        self.env.update({"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / ".config")})
        self.env.pop("RH_AGY_AGENTS_DIR", None)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sh(self, *args, env=None):
        return subprocess.run(["bash", str(INSTALL)] + list(args), env=env or self.env, cwd=str(self.proj),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)

    def links(self, d: Path):
        return sorted(p.name for p in d.iterdir() if p.is_symlink()) if d.is_dir() else []

    def test_dry_run_changes_nothing(self):
        r = self.sh("--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("[dry-run]", r.stdout)
        self.assertEqual(list(self.proj.iterdir()), [])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_project_install_idempotent_and_uninstall(self):
        r = self.sh("--target", "all", "--scope", "project")
        self.assertEqual(r.returncode, 0, r.stdout)
        for d in (self.proj / ".agents" / "skills", self.proj / ".claude" / "skills"):
            self.assertEqual(self.links(d), SKILL_NAMES)
            self.assertTrue((d / ".research-harness.tsv").is_file())
            for n in SKILL_NAMES:
                self.assertEqual(Path(os.readlink(d / n)), ROOT / "skills" / n)
        rh_link = self.home / ".local" / "bin" / "rh"
        self.assertEqual(Path(os.readlink(rh_link)), ROOT / "bin" / "rh")
        agent = self.home / ".gemini" / "config" / "agents" / "rh-readonly.md"
        self.assertTrue(agent.is_symlink() and agent.exists())
        again = self.sh("--target", "all", "--scope", "project")
        self.assertEqual(again.returncode, 0)
        self.assertNotIn(" + ", again.stdout)
        manifest = (self.proj / ".agents" / "skills" / ".research-harness.tsv").read_text().splitlines()
        self.assertEqual(len(manifest), len(SKILL_NAMES))  # no duplicate entries
        un = self.sh("--scope", "project", "--uninstall")
        self.assertEqual(un.returncode, 0, un.stdout)
        self.assertEqual(self.links(self.proj / ".agents" / "skills"), [])
        self.assertFalse((self.proj / ".agents" / "skills" / ".research-harness.tsv").exists())
        self.assertTrue(rh_link.is_symlink())  # shared items survive a project uninstall
        g = self.sh("--scope", "global", "--uninstall")
        self.assertEqual(g.returncode, 0, g.stdout)
        self.assertFalse(rh_link.exists() or rh_link.is_symlink())
        self.assertFalse(agent.exists() or agent.is_symlink())

    def test_codex_fallback_tracks_updates_and_preserves_user_changes(self):
        from rh.skillcopy import inventory, sync
        folder = self.proj / ".codex/skills/research-harness"
        self.assertEqual(self.sh("--target", "codex").returncode, 0)
        self.assertEqual(inventory(folder), inventory(ROOT / "skills"))
        revised = self.tmp / "new-version"
        shutil.copytree(ROOT / "skills", revised)
        rel = "research-copilot/SKILL.md"
        (revised / rel).write_text("new release")
        sync(self.proj, source=revised)
        self.assertEqual((folder / rel).read_text(), "new release")
        self.assertEqual(self.sh("--target", "codex").returncode, 0)
        (folder / rel).write_text("local change")
        self.assertEqual(self.sh("--target", "codex").returncode, 1)
        self.assertEqual(self.sh("--target", "codex","--uninstall").returncode, 1)
        self.assertEqual((folder / rel).read_text(), "local change")

    def test_unregistered_copy_requires_known_exact_snapshot(self):
        from rh import skillcopy
        folder = self.proj / ".codex/skills/research-harness"
        folder.mkdir(parents=True)
        local = folder / "custom.md"
        local.write_text("untouched")
        with self.assertRaises(ValueError):
            skillcopy.sync(self.proj)
        self.assertEqual(local.read_text(), "untouched")
        fingerprint = skillcopy.digest_tree(skillcopy.inventory(folder))
        with mock.patch.object(skillcopy, "LEGACY", {fingerprint}):
            skillcopy.sync(self.proj, uninstall=True)
            self.assertTrue(local.exists())
            skillcopy.sync(self.proj)
            self.assertEqual(skillcopy.inventory(folder), skillcopy.inventory(ROOT / "skills"))

    def test_existing_user_skill_is_never_touched(self):
        d = self.proj / ".agents" / "skills"
        (d / "lit-scout").mkdir(parents=True)
        (d / "lit-scout" / "SKILL.md").write_text("mine")
        (d / "my-skill").mkdir()
        os.symlink("/somewhere/else", d / "exp-ledger")
        r = self.sh("--target", "codex", "--no-bin", "--no-agent")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("conflict", r.stdout)
        self.assertEqual((d / "lit-scout" / "SKILL.md").read_text(), "mine")
        self.assertEqual(os.readlink(d / "exp-ledger"), "/somewhere/else")
        self.sh("--scope", "project", "--uninstall")
        self.assertEqual((d / "lit-scout" / "SKILL.md").read_text(), "mine")
        self.assertTrue((d / "my-skill").is_dir())
        self.assertEqual(os.readlink(d / "exp-ledger"), "/somewhere/else")

    def test_renamed_skill_link_is_pruned(self):
        d = self.proj / ".claude" / "skills"
        d.mkdir(parents=True)
        old = ROOT / "skills" / "workspace-init"  # an older release's name, no longer in the repo
        os.symlink(old, d / "workspace-init")
        (d / ".research-harness.tsv").write_text("%s\t%s\n" % (d / "workspace-init", old))
        os.symlink("/user/own-skill", d / "mine")
        r = self.sh("--target", "claude", "--no-bin", "--no-agent")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse((d / "workspace-init").is_symlink())
        self.assertIn("research-copilot", self.links(d))
        self.assertEqual(os.readlink(d / "mine"), "/user/own-skill")
        self.assertNotIn("workspace-init", (d / ".research-harness.tsv").read_text())

    def test_link_changed_after_install_is_kept_on_uninstall(self):
        self.sh("--target", "claude", "--no-bin", "--no-agent")
        d = self.proj / ".claude" / "skills"
        os.remove(d / "idea-gate")
        os.symlink("/user/replaced", d / "idea-gate")
        r = self.sh("--target", "claude", "--uninstall")
        self.assertIn("left untouched", r.stdout)
        self.assertEqual(os.readlink(d / "idea-gate"), "/user/replaced")
        self.assertIn("idea-gate", (d / ".research-harness.tsv").read_text())

    def test_global_scope_honours_overrides(self):
        env = dict(self.env, RH_AGY_SKILLS_DIR=str(self.tmp / "agy-skills"), RH_CODEX_SKILLS_DIR=str(self.tmp / "codex-skills"))
        r = self.sh("--target", "all", "--scope", "global", "--no-bin", "--no-agent", env=env)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.links(self.tmp / "agy-skills"), SKILL_NAMES)
        self.assertEqual(self.links(self.tmp / "codex-skills"), SKILL_NAMES)
        self.assertEqual(self.links(self.home / ".claude" / "skills"), SKILL_NAMES)
        self.assertFalse((self.proj / ".agents").exists())

    def test_refuses_repo_and_bad_args(self):
        self.assertEqual(self.sh("--project", str(ROOT)).returncode, 2)
        self.assertEqual(self.sh("--target", "vim").returncode, 2)
        self.assertEqual(self.sh("--bogus").returncode, 2)


if __name__ == "__main__":
    unittest.main()
