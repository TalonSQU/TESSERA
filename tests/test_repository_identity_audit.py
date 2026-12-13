"""Read-only inventory and regression gate for legacy GitHub owner references."""
import json
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OLD = b"Sashi" + b"do01"
LEGACY = re.compile(re.escape(OLD), re.IGNORECASE)
LICENSES = {"LICENSE", "skills/microversion-release/LICENSE.txt",
            "skills/project-audit/LICENSE.txt", "skills/project-cleanup/LICENSE.txt",
            "skills/repository-workflow/LICENSE.txt", "skills/flow-parity/LICENSE.txt"}


def historical_line(path, line):
    if path in LICENSES:
        return line == b"Copyright (c) 2026 " + OLD
    if path == "tools/catalog_index.py":
        return line == b'LEGACY_REPO = "' + OLD + b'/TESSERA"'
    if path == "tests/test_catalog_package_update.py":
        return line.strip() == b'self.index = {"schema_version": 1, "repository": "' + OLD + b'/TESSERA",'
    if path == "docs/RELEASE_PUBLICATION.md":
        return line.startswith("По состоянию на 23.11.2026 на публичном GitHub ".encode()
                               + b"`" + OLD + b"/TESSERA` "
                               + "(ныне `TalonSQU/TESSERA`)".encode())
    if path == "docs/RELEASE_PUBLICATION.en.md":
        return line.startswith(b"As of 23 November 2026, public `" + OLD
                               + b"/TESSERA` (now `TalonSQU/TESSERA`)")
    return False


class RepositoryIdentityAudit(unittest.TestCase):
    def test_flow_parity_license_exception_is_exact(self):
        path = "skills/flow-parity/LICENSE.txt"
        line = b"Copyright (c) 2026 " + OLD
        self.assertTrue(historical_line(path, line))
        self.assertFalse(historical_line(path, line + b" extra"))
        self.assertFalse(historical_line(path, b"https://github.com/" + OLD + b"/FlowParity"))
        self.assertFalse(historical_line("skills/flow-parity/README.md", line))

    def test_tracked_identity_inventory(self):
        raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        paths = sorted(set(p for p in raw.decode("utf-8").split("\0") if p))
        self.assertTrue(paths)
        matches, unexpected = {}, {}
        for path in paths:
            candidate = ROOT / path
            self.assertTrue(candidate.is_file() and not candidate.is_symlink(), path)
            for i, line in enumerate(candidate.read_bytes().splitlines(), 1):
                hits = LEGACY.findall(line)
                if hits:
                    matches.setdefault(path, []).append(i)
                    if len(hits) != 1 or not historical_line(path, line):
                        unexpected.setdefault(path, []).append(i)
        print("OWNER_MIGRATION_AUDIT " + json.dumps(
            {"files": len(paths), "matched_files": len(matches), "matches": matches,
             "unexpected": unexpected}, sort_keys=True), flush=True)
        self.assertEqual(unexpected, {}, "Unexpected legacy owner reference")
