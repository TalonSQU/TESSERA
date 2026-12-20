"""UP01/UP02 source package contract, with legacy format compatibility."""
from __future__ import annotations

import ast
import hashlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import build_catalog_package as builder
import verify_catalog_package as verifier
from catalog_package_policy import CODEX_FILES, HTTP_FILES, TRANSACTION_FILES, UPDATE_FILES, requires_update_files, update_files


class UpdatePackageTests(unittest.TestCase):
    VERSION = "0.0.97"
    SHA = "a" * 40

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.archive = self.root / "catalog.zip"
        for name in ("README.md", "README.en.md", "LICENSE"):
            self.write(name, "fixture\n")
        self.write("VERSION", self.VERSION + "\n")
        self.skill = "skills/alpha"
        self.write(self.skill + "/SKILL.md", "---\nname: alpha\n---\n")
        self.write(self.skill + "/VERSION", "0.0.1\n")
        for name in ("CHANGELOG.md", "CHANGELOG.en.md"):
            self.write(self.skill + "/" + name, "## 0.0.1\n")
        self.write(self.skill + "/tests/test_example.py", "# excluded fixture\n")
        self.index = {"schema_version": 1, "repository": "Sashido01/TESSERA",
                      "skills": [{"id": "alpha", "path": self.skill, "version": "0.0.1",
                                  "ref": "refs/tags/alpha/v0.0.1"}]}
        for name in UPDATE_FILES - {"CATALOG.json"}:
            self.write(name, "# fixture\n")
        self.write_index()
        self.prefix = "TESSERA-" + self.VERSION + "/"

    def write(self, name, data):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")

    def write_index(self):
        self.write("CATALOG.json", json.dumps(self.index))

    def build(self):
        return builder.package_bytes(self.source, self.VERSION, self.SHA)

    def verify(self, raw):
        self.archive.write_bytes(raw)
        return verifier.verify(self.archive, version=self.VERSION, source_commit=self.SHA)

    def repack(self, changes):
        # Recompute the manifest as an adversary could; semantic checks must still reject.
        with zipfile.ZipFile(io.BytesIO(self.build())) as archive:
            files = {name[len(self.prefix):]: archive.read(name) for name in archive.namelist()}
        manifest = json.loads(files.pop("MANIFEST.json"))
        changes(files)
        manifest["files"] = [{"path": name, "bytes": len(body),
                              "sha256": hashlib.sha256(body).hexdigest()}
                             for name, body in sorted(files.items())]
        files["MANIFEST.json"] = json.dumps(manifest).encode("utf-8")
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            for name, body in sorted(files.items()):
                entry = zipfile.ZipInfo(self.prefix + name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, body)
        return output.getvalue()

    def test_exact_update_files_and_legacy_exclusions(self):
        raw = self.build()
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = {name[len(self.prefix):] for name in archive.namelist()}
        self.assertTrue(UPDATE_FILES.issubset(names))
        self.assertNotIn(self.skill + "/tests/test_example.py", names)
        self.assertEqual(raw, self.build())
        self.assertEqual(self.verify(raw)["status"], "PASS")

    def test_missing_update_file_refused_by_builder(self):
        (self.source / "tools/profile_plan.py").unlink()
        with self.assertRaisesRegex(builder.PackageError, "PACKAGE_INVALID_FILE"):
            self.build()

    def test_index_version_mismatch_refused_by_builder(self):
        self.index["skills"][0].update(version="0.0.2", ref="refs/tags/alpha/v0.0.2")
        self.write_index()
        with self.assertRaisesRegex(builder.PackageError, "PACKAGE_UPDATE_CATALOG_INVALID"):
            self.build()

    def test_missing_file_with_consistent_manifest_refused(self):
        raw = self.repack(lambda files: files.pop("tools/skill_tree.py"))
        with self.assertRaisesRegex(verifier.VerificationError, "CATALOG_UPDATE_CONTRACT_INVALID"):
            self.verify(raw)

    def test_unexpected_file_with_consistent_manifest_refused(self):
        raw = self.repack(lambda files: files.update({"other.py": b"# extra fixture"}))
        with self.assertRaisesRegex(verifier.VerificationError, "CATALOG_UPDATE_CONTRACT_INVALID"):
            self.verify(raw)

    def test_wrong_index_version_with_consistent_manifest_refused(self):
        self.index["skills"][0].update(version="0.0.2", ref="refs/tags/alpha/v0.0.2")
        raw = self.repack(lambda files: files.update({"CATALOG.json": json.dumps(self.index).encode()}))
        with self.assertRaisesRegex(verifier.VerificationError, "CATALOG_UPDATE_CONTRACT_INVALID"):
            self.verify(raw)

    def test_new_stage_tool_version_gate(self):
        self.assertNotIn("tools/gh_stage.py", update_files("0.0.97"))
        for version in ("0.0.98", "0.1.0"):
            self.assertIn("tools/gh_stage.py", update_files(version))

    def test_raw_export_version_gate(self):
        self.assertNotIn("tools/catalog_raw.py", update_files("0.0.122"))
        for version in ("0.0.123", "0.1.0"):
            self.assertIn("tools/catalog_raw.py", update_files(version))

    def test_transaction_version_gate(self):
        for version in ("0.0.97", "0.0.123", "0.0.124"):
            self.assertFalse(TRANSACTION_FILES & update_files(version))
        for version in ("0.0.125", "0.1.0", "1.0.0"):
            self.assertTrue(TRANSACTION_FILES <= update_files(version))

    def test_http_helpers_version_gate(self):
        self.assertNotIn("tools/catalog_http_frame.py", update_files("0.1.78"))
        self.assertNotIn("tools/catalog_http_diagnostics.py", update_files("0.1.78"))
        self.assertIn("tools/catalog_http_frame.py", update_files("0.1.79"))
        self.assertIn("tools/catalog_http_diagnostics.py", update_files("0.1.79"))

    def test_transaction_package_contains_import_closure(self):
        # Build with the real library sources but a synthetic skill catalog.
        self.VERSION = "0.1.79"
        self.prefix = "TESSERA-" + self.VERSION + "/"
        self.index["repository"] = "TalonSQU/TESSERA"
        self.write_index()
        self.write("VERSION", self.VERSION + "\n")
        tools = pathlib.Path(builder.__file__).resolve().parent
        for name in sorted(update_files(self.VERSION) - UPDATE_FILES):
            self.write(name, (tools / pathlib.Path(name).name).read_text(encoding="utf-8"))
        # Base tools must also be real, rather than the old schema fixture.
        for name in sorted(n for n in UPDATE_FILES if n.endswith(".py")):
            self.write(name, (tools / pathlib.Path(name).name).read_text(encoding="utf-8"))
        raw = self.build()
        self.assertEqual(raw, self.build())
        self.assertEqual(self.verify(raw)["status"], "PASS")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = {n[len(self.prefix):] for n in archive.namelist()}
            local = {p.stem for p in tools.glob("*.py")}
            for name in update_files(self.VERSION):
                if not name.endswith(".py"):
                    continue
                syntax = ast.parse(archive.read(self.prefix + name))
                for node in ast.walk(syntax):
                    imports = ([node.module] if isinstance(node, ast.ImportFrom) else
                               [a.name for a in node.names] if isinstance(node, ast.Import) else [])
                    for module in imports:
                        if module in local:
                            self.assertIn("tools/" + module + ".py", members,
                                          name + " requires " + module)
            self.assertNotIn("tools/check_official_catalog_pins.py", members)
        altered = self.repack(lambda files: files.pop("tools/profile_lock.py"))
        with self.assertRaisesRegex(verifier.VerificationError, "CATALOG_UPDATE_CONTRACT_INVALID"):
            self.verify(altered)
        (self.source / "tools/profile_move.py").unlink()
        with self.assertRaisesRegex(builder.PackageError, "PACKAGE_INVALID_FILE"):
            self.build()

    def test_cross_boundary_packages_and_historical_readback(self):
        # The old ZIPs survive source advancement. Expected versions and
        # representative membership are specified independently of the policy.
        versions = (
            ("0.0.96", False, False, False),
            ("0.0.98", True, False, False),
            ("0.0.99", True, False, False),
            ("0.0.100", True, False, False),
            ("0.1.0", True, True, True),
            ("0.1.78", True, True, True),
            ("0.1.79", True, True, True),
            ("0.1.99", True, True, True),
            ("0.2.0", True, True, True),
            ("0.99.99", True, True, True),
            ("1.0.0", True, True, True),
        )
        self.index["repository"] = "TalonSQU/TESSERA"
        self.write_index()
        for name in sorted(TRANSACTION_FILES | {"tools/gh_stage.py", "tools/catalog_raw.py"} | HTTP_FILES | CODEX_FILES):
            self.write(name, "# test-only fixture\n")
        archives = []
        for number, (version, stage, raw_export, rollback) in enumerate(versions, 1):
            with self.subTest(build=version):
                # Exercise both LF and CRLF on every platform, preserving exact bytes.
                expected_version_bytes = (version + ("\n" if number % 2 else "\r\n")).encode("ascii")
                (self.source / "VERSION").write_bytes(expected_version_bytes)
                # Distinct synthetic commit identities, not actual Git provenance.
                sha = format(number, "040x")
                raw = builder.package_bytes(self.source, version, sha)
                archive = self.root / ("TESSERA-catalog-v" + version + ".zip")
                archive.write_bytes(raw)
                with zipfile.ZipFile(archive) as zf:
                    prefix = "TESSERA-" + version + "/"
                    names = set(zf.namelist())
                    self.assertTrue(all(name.startswith(prefix) for name in names))
                    self.assertEqual(zf.read(prefix + "VERSION"), expected_version_bytes)
                    self.assertEqual(prefix + "tools/gh_stage.py" in names, stage)
                    self.assertEqual(prefix + "tools/catalog_raw.py" in names, raw_export)
                    self.assertEqual(prefix + "tools/profile_rollback.py" in names, rollback)
                    for helper in HTTP_FILES:
                        self.assertEqual(prefix + helper in names,
                                         tuple(map(int, version.split("."))) >= (0, 1, 79))
                    for helper in CODEX_FILES:
                        self.assertEqual(prefix + helper in names,
                                         tuple(map(int, version.split("."))) >= (0, 1, 83))
                archives.append((version, sha, archive, hashlib.sha256(raw).hexdigest()))
        self.assertEqual(len(archives), len(versions))
        self.assertEqual((self.source / "VERSION").read_text(encoding="utf-8").strip(), "1.0.0")
        for version, sha, archive, digest in archives:
            with self.subTest(historical_read=version):
                result = verifier.verify(archive, version=version, source_commit=sha)
                self.assertEqual(result["status"], "PASS")
                self.assertEqual(result["catalog_version"], version)
                self.assertEqual(result["source_commit_sha_claim"], sha)
                self.assertEqual(result["archive_sha256"], digest)
                self.assertEqual(result["attestation"], "NOT_VERIFIED")
                with self.assertRaisesRegex(verifier.VerificationError, "CATALOG_MANIFEST_MISMATCH"):
                    verifier.verify(archive, version=version, source_commit="f" * 40)
                if version != "1.0.0":
                    with self.assertRaisesRegex(verifier.VerificationError, "CATALOG_ENTRY_UNSAFE"):
                        verifier.verify(archive, version="1.0.0", source_commit=sha)
                # Re-read after the refusals: verifying does not mutate the archive.
                self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), digest)
                self.assertEqual(verifier.verify(archive, version=version, source_commit=sha)["status"],
                                 "PASS")

    def test_version_gate(self):
        for version in ("0.0.21", "0.0.96"):
            self.assertFalse(requires_update_files(version))
        for version in ("0.0.97", "0.0.100", "0.1.0", "1.0.0"):
            self.assertTrue(requires_update_files(version))


if __name__ == "__main__":
    unittest.main()
