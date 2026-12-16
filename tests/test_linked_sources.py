from unittest import mock

from rh import datachecks, planning, util
from rh.bridges import common
from tests._util import ProjectCase


class LinkedSourcesTest(ProjectCase):
    def setUp(self):
        super().setUp()
        home = self.tmp / "framework"
        self.package = home / "packs/example/project"
        self.config = self.package / "configs"
        self.config.mkdir(parents=True)
        (self.config / "a.json").write_text("{}")
        root = self.project / "configs"
        root.rmdir()
        root.symlink_to(self.config)
        util.write_json(self.project / ".research/packs.json", {"example": {}})
        patch = mock.patch.object(util, "RH_HOME", home)
        patch.start()
        self.addCleanup(patch.stop)

    def rejected(self, filename):
        with self.assertRaises(util.RHError):
            planning._read(self.project, filename, ("configs",))
        with self.assertRaises(util.RHError):
            datachecks._digest(self.project, filename, {})

    def test_only_installed_pack_and_matching_root(self):
        path = "configs/a.json"
        name, text, sha = planning._read(self.project, path, ("configs",))
        self.assertEqual((name, text), (path, "{}"))
        self.assertEqual(sha, datachecks._digest(self.project, path, {}))
        self.assertEqual(util.rel(self.project / path, self.project), path)
        util.write_json(self.project / ".research/packs.json", {"other": {}})
        self.rejected(path)

    def test_nested_links_and_traversal_stay_blocked(self):
        foreign = self.package / "outside.json"
        foreign.write_text("{}")
        (self.config / "link.json").symlink_to(foreign)
        (self.config / "nested").symlink_to(self.package)
        for path in ("configs/link.json", "configs/nested/outside.json", "configs/../outside.json"):
            self.rejected(path)
        with self.assertRaises(util.RHError):
            planning._read(self.project, "configs/a.json", ("research",))

    def test_write_audit_includes_versioned_code(self):
        before = common.snapshot(self.project)
        (self.config / "b.json").write_text("{}")
        self.assertEqual(common.changed_files(self.project, before), ["configs/b.json"])
