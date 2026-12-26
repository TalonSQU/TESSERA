"""Offline contract checks for the disposable Codex discovery probe."""
import pathlib
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_codex_discovery_pilot as pilot


class DiscoveryProbeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)
        self.path = self.root / "example" / "SKILL.md"
        self.expected = {"example": self.path}
        self.row = {"name": "example", "path": str(self.path), "scope": "repo", "enabled": True}

    def test_exact_enabled_repo_identity(self):
        pilot.observed({"data": [{"skills": [self.row]}]}, self.expected)
        for rows in ([], [self.row, self.row], [{**self.row, "enabled": False}],
                     [{**self.row, "scope": "user"}], [{**self.row, "path": str(self.root / "other")}]):
            with self.subTest(rows=rows), self.assertRaises(pilot.ProbeError):
                pilot.observed({"data": [{"skills": rows}]}, self.expected)

    def test_other_scope_collision_is_reported_without_selecting_it(self):
        response = {"data": [{"skills": [self.row, {**self.row, "scope": "user"}]}]}
        self.assertTrue(pilot.observed(response, self.expected))

    def test_tessera_self_source_is_copied_exactly(self):
        path, digest = pilot.tessera_skill(self.root)
        source = pilot.ROOT / "skills" / "repository-workflow" / "SKILL.md"
        import hashlib
        self.assertEqual(path.read_bytes(), source.read_bytes())
        self.assertEqual(digest, hashlib.sha256(source.read_bytes()).hexdigest())

    def test_malformed_group_fails_with_bounded_error(self):
        with self.assertRaises(pilot.ProbeError):
            pilot.observed({"data": [None]}, self.expected)

    def test_synthetic_skill_uses_valid_frontmatter(self):
        path = pilot.synthetic_skill(self.root, "example")
        self.assertEqual(path.read_text(encoding="utf-8").splitlines()[:3],
                         ["---", "name: example", "description: Synthetic discovery probe example"])

    def test_probe_rejects_relative_executable(self):
        with self.assertRaisesRegex(pilot.ProbeError, "PROBE_EXECUTABLE"):
            pilot.probe(pathlib.Path("codex"))

    @unittest.skipUnless(os.name == "nt", "Windows executable policy")
    def test_windows_rejects_command_wrappers(self):
        wrapper = self.root / "codex.cmd"
        wrapper.write_text("echo synthetic", encoding="utf-8")
        with self.assertRaisesRegex(pilot.ProbeError, "PROBE_EXECUTABLE"):
            pilot.probe(wrapper)
