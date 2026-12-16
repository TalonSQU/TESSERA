"""TESSERA source-only storage policy, including committed Git tree evidence."""
import os
from pathlib import Path
import re
import stat
import tempfile
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
MAX_BLOB = 1024 * 1024
MAX_TREE_OUTPUT = 4 * 1024 * 1024
GENERATED = frozenset({
    b"__pycache__", b".pytest_cache", b".mypy_cache", b".ruff_cache",
    b".cache", b".venv", b"venv", b"node_modules", b".tox", b".nox",
    b"build", b"dist", b".tmp", b".tessera-local", b".external",
})
SUFFIXES = (b".pyc", b".pyo", b".tmp", b".log", b".exe", b".dll",
            b".pyd", b".whl", b".zip", b".tar", b".tar.gz", b".bak")
OID = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")

# Exact TESSERA policy, not a generic project template. New permanent root
# entries require a reviewed policy change; generated areas are not Git source.
ROOT_FILES = frozenset({
    ".gitattributes", ".gitignore", "AGENTS.en.md", "AGENTS.md", "CATALOG.json",
    "CHANGELOG.en.md", "CHANGELOG.md", "CODE_OF_CONDUCT.en.md",
    "CODE_OF_CONDUCT.md", "CONTRIBUTING.en.md", "CONTRIBUTING.md", "LICENSE",
    "README.en.md", "README.md", "SECURITY.en.md", "SECURITY.md", "UPDATE.en.md",
    "UPDATE.md", "VERSION", "release-checks.json",
    "release-checks-microversion-release.json", "release-checks-project-audit.json",
    "release-checks-project-cleanup.json", "release-checks-repository-workflow.json",
})
ROOT_DIRS = frozenset({".github", "core", "docs", "skills", "tests", "tools"})
WORKTREE_DIRS = frozenset({".external", ".tmp", ".tessera-local", "dist"})


def committed_root_allowed(path):
    head, sep, _ = path.partition(b"/")
    allowed = ROOT_DIRS if sep else ROOT_FILES
    return head in {name.encode("ascii") for name in allowed}


def assess_worktree_root(root):
    """Observe immediate entries, including ignored ones; never follow or delete.

    Existing approved output directories are not recursively validated here.
    Counts/codes only, no unexpected file names or contents in CI logs.
    """
    violations = []
    entries = 0
    with os.scandir(root) as children:
        for entry in children:
            entries += 1
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError:
                violations.append("ROOT_ENTRY_UNREADABLE")
                continue
            mode = info.st_mode
            reparse = getattr(info, "st_file_attributes", 0) & 0x400
            if reparse or stat.S_ISLNK(mode):
                violations.append("ROOT_LINK_OR_REPARSE")
            elif entry.name == ".git":
                if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                    violations.append("ROOT_ENTRY_TYPE")
            elif entry.name in ROOT_FILES:
                if not stat.S_ISREG(mode):
                    violations.append("ROOT_ENTRY_TYPE")
            elif entry.name in ROOT_DIRS or entry.name in WORKTREE_DIRS:
                if not stat.S_ISDIR(mode):
                    violations.append("ROOT_ENTRY_TYPE")
            else:
                violations.append("ROOT_UNEXPECTED_ENTRY")
    return {"entries": entries, "violations": sorted(violations),
            "deletion_authorized": False}


def assess(raw):
    """Report codes/counts only; this is TESSERA policy, not a deletion plan."""
    if not raw or len(raw) > MAX_TREE_OUTPUT or not raw.endswith(b"\0"):
        raise ValueError("STORAGE_TREE_FRAME_INVALID")
    violations = []
    names = set()
    total = 0
    for row in raw[:-1].split(b"\0"):
        header, separator, path = row.partition(b"\t")
        fields = header.split()
        if not separator or len(fields) != 4 or not path or path in names:
            raise ValueError("STORAGE_TREE_RECORD_INVALID")
        mode, kind, oid, size = fields
        if not OID.fullmatch(oid):
            raise ValueError("STORAGE_TREE_OID_INVALID")
        names.add(path)
        if not committed_root_allowed(path):
            violations.append("STORAGE_UNEXPECTED_ROOT")
        if kind != b"blob" or mode not in {b"100644", b"100755"}:
            violations.append("STORAGE_NON_SOURCE_ENTRY")
            continue
        if not size.isdigit() or len(size) > 20:
            raise ValueError("STORAGE_TREE_SIZE_INVALID")
        count = int(size)
        total += count
        if count > MAX_BLOB:
            violations.append("STORAGE_BLOB_BUDGET")
        parts = path.lower().split(b"/")
        if any(part in GENERATED for part in parts) or parts[-1].endswith(SUFFIXES):
            violations.append("STORAGE_GENERATED_FILE")
    return {"entries": len(names), "logical_blob_bytes": total,
            "violations": violations, "deletion_authorized": False}


def record(path, size, mode=b"100644", kind=b"blob"):
    return b" ".join((mode, kind, b"a" * 40, str(size).encode())) + b"\t" + path + b"\0"


class StorageHygieneTests(unittest.TestCase):
    def test_policy_rejects_generated_and_oversized(self):
        raw = record(b"tools/code.py", 50) + record(b"build/file", 1) + record(b"tools/a.PYC", 1)
        raw += record(b"docs/big.txt", MAX_BLOB + 1)
        self.assertEqual(assess(raw)["violations"], [
            "STORAGE_UNEXPECTED_ROOT", "STORAGE_GENERATED_FILE",
            "STORAGE_GENERATED_FILE", "STORAGE_BLOB_BUDGET"])

    def test_policy_preserves_source_and_reports_bytes(self):
        result = assess(record(b"tools/a.py", 12) + record(b"README.md", 8))
        self.assertEqual(result["logical_blob_bytes"], 20)
        self.assertEqual(result["violations"], [])
        self.assertFalse(result["deletion_authorized"])

    def test_malformed_and_nonregular(self):
        for raw in (b"", record(b"a", 1)[:-1], record(b"a", 1) * 2, b"bad\0"):
            with self.assertRaises(ValueError):
                assess(raw)
        self.assertEqual(assess(record(b"tools/link", 1, mode=b"120000"))["violations"],
                         ["STORAGE_NON_SOURCE_ENTRY"])

    def test_committed_root_policy(self):
        for path in (b"unknown.txt", b"README.md/x", b"tools", b"TOOLS/a.py",
                     b".tmp/a", b"dist/a", b".env"):
            with self.subTest(path=path):
                self.assertIn("STORAGE_UNEXPECTED_ROOT", assess(record(path, 1))["violations"])

    def test_worktree_root_ignored_hidden_and_wrong_type(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".git").write_text("gitdir: fixture", encoding="utf-8")
            (root / "README.md").write_text("fixture", encoding="utf-8")
            (root / "tools").mkdir()
            (root / "dist").mkdir()
            self.assertEqual(assess_worktree_root(root)["violations"], [])
            (root / ".env").write_text("fixture", encoding="utf-8")
            (root / "VERSION").mkdir()
            (root / "docs").write_text("wrong type", encoding="utf-8")
            result = assess_worktree_root(root)
            self.assertEqual(result["violations"], [
                "ROOT_ENTRY_TYPE", "ROOT_ENTRY_TYPE", "ROOT_UNEXPECTED_ENTRY"])
            self.assertFalse(result["deletion_authorized"])
            self.assertTrue((root / ".env").is_file())
            self.assertEqual(assess_worktree_root(root), result)

    def test_worktree_root_link(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "docs").mkdir()
            try:
                (root / "tools").symlink_to(root / "docs", target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation unavailable")
            self.assertEqual(assess_worktree_root(root)["violations"],
                             ["ROOT_LINK_OR_REPARSE"])

    def test_exact_worktree_root(self):
        self.assertEqual(assess_worktree_root(ROOT)["violations"], [])

    def test_exact_checked_out_tree(self):
        # Trusted CI checkout only; do not discard inherited Git restrictions.
        self.assertFalse(any(key.upper().startswith("GIT_") and key.upper() != "GIT_PAGER"
                             for key in os.environ), "STORAGE_GIT_CONTEXT_UNSAFE")
        proc = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "-l", "-z", "HEAD"],
                              stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=20, check=False)
        self.assertEqual(proc.returncode, 0, "STORAGE_GIT_FAILED")
        result = assess(proc.stdout)
        self.assertEqual(result["violations"], [])


if __name__ == "__main__":
    unittest.main()
