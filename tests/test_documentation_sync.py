"""Regression tests for bounded documentation synchronization."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from sync_documentation import (END, START, SECURITY_END, SECURITY_START, inspect,
                                render_readme, render_security)
from audit_documentation import record


class DocumentationSyncTests(unittest.TestCase):
    def test_refresh_preserves_descriptions_and_replaces_version(self):
        body = f"{START}\nold\n{END}\n| [Audit](skills/audit/README.md) | Purpose | 0.0.1 — candidate |\n"
        result = render_readme(body, {"audit": "0.0.2"}, "0.3.4", False)
        self.assertIn("Purpose | 0.0.2 — candidate", result)
        self.assertIn("`0.3.4`", result)
        self.assertEqual(render_readme(result, {"audit": "0.0.2"}, "0.3.4", False), result)

    def test_refuses_missing_markers_and_unexplained_catalog_changes(self):
        with self.assertRaisesRegex(ValueError, "STATUS_MARKERS_INVALID"):
            render_readme("no markers", {}, "0.3.4", False)
        with self.assertRaisesRegex(ValueError, "CATALOG_ROWS_REQUIRE_MANUAL_EDIT"):
            render_readme(START + END, {"new-skill": "0.0.1"}, "0.3.4", False)

    def test_repository_has_current_projections_and_links(self):
        self.assertEqual(inspect(ROOT), [])

    def test_local_link_check_reports_missing_target(self):
        from check_release_inventory import relative_links
        self.assertEqual(relative_links("docs/a.md", "[ok](../README.md) [bad](missing.md)",
                                        {"README.md", "docs/a.md"}), ["docs/missing.md"])

    def test_security_projection_tracks_source_and_refuses_missing_markers(self):
        body = SECURITY_START + "\nold\n" + SECURITY_END
        updated = render_security(body, "0.3.5", False)
        self.assertIn("`0.3.5`", updated)
        self.assertEqual(updated, render_security(updated, "0.3.5", False))
        with self.assertRaisesRegex(ValueError, "SECURITY_MARKERS_INVALID"):
            render_security("old policy", "0.3.5", True)

    def test_audit_marks_claims_and_preserves_binary_identity(self):
        row = record("SECURITY.md", b"## Supported versions\n")
        self.assertEqual(row["findings"], [{"line": 1, "rule": "CURRENT_CLAIM"}])
        binary = record("asset.bin", b"\xff")
        self.assertFalse(binary["text"])
        self.assertEqual(len(binary["sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
