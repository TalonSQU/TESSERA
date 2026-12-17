"""Independent expected bytes and negative controls for supplied backup evidence."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import recovery_manifest as rm


def row(path, data):
    return {"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def pin(value):
    # Independent reference serialization for this JSON contract.
    return hashlib.sha256(json.dumps(value, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def sample():
    expected = {"runtime_id": hashlib.sha256(b"runtime").hexdigest(),
                "recovery_commit": "a" * 40,
                "runtime": [row("app.bin", b"one"), row("cfg/data", b"two")],
                "recovery": [row("src/app", b"source"), row("README.md", b"docs")]}
    return {"schema_version": 1, "expected_sha256": pin(expected),
            "observed_complete": True, "expected": expected,
            "observed": copy.deepcopy(expected)}


class RecoveryManifestTests(unittest.TestCase):
    def blocked(self, value, reason):
        with self.assertRaisesRegex(rm.PlanError, "^" + reason + "$"):
            rm.check(value)

    def test_exact_match_and_order_independent_membership(self):
        value = sample()
        value["observed"]["runtime"].reverse()
        result = rm.check(value)
        self.assertEqual(result["status"], "SUPPLIED_MANIFESTS_MATCH")
        self.assertEqual(result["runtime"], {"missing": 0, "extra": 0, "changed": 0, "matching": 2})
        self.assertEqual(result["recovery"], result["runtime"])
        self.assertFalse(result["deletion_authorized"])
        for key in ("provenance", "live_completeness", "recovery_exercise"):
            self.assertEqual(result[key], "NOT_VERIFIED")

    def test_same_runtime_different_recovery(self):
        value = sample()
        value["observed"]["recovery"][0] = row("src/app", b"different")
        result = rm.check(value)
        self.assertEqual(result["status"], "DIFFERENT")
        self.assertEqual(result["runtime"]["matching"], 2)
        self.assertEqual(result["recovery"]["changed"], 1)

    def test_recovery_commit_and_runtime_identity(self):
        for key, bad in (("runtime_id", None), ("runtime_id", "b"*64),
                         ("recovery_commit", "b"*40)):
            value = sample()
            value["observed"][key] = bad
            self.assertEqual(rm.check(value)["status"], "DIFFERENT")

    def test_legacy_runtime_only_never_full_match(self):
        value = sample()
        value["observed"].update(recovery=None, recovery_commit=None, runtime_id=None)
        result = rm.check(value)
        self.assertEqual(result["status"], "LEGACY_RUNTIME_ONLY")
        self.assertEqual(result["runtime_identity"], "UNKNOWN")
        self.assertIsNone(result["recovery"])
        value["observed"]["runtime"].pop()
        self.assertEqual(rm.check(value)["status"], "DIFFERENT")

    def test_missing_extra_and_size_or_hash_difference(self):
        value = sample()
        value["observed"]["runtime"] = [row("app.bin", b"ONE"), row("new", b"two")]
        result = rm.check(value)
        self.assertEqual(result["runtime"], {"missing": 1, "extra": 1, "changed": 1, "matching": 0})
        value = sample()
        value["observed"]["runtime"][0]["size"] += 1
        self.assertEqual(rm.check(value)["runtime"]["changed"], 1)
        value = sample()
        value["observed"]["recovery"] = []
        self.assertEqual(rm.check(value)["recovery"]["missing"], 2)

    def test_pin_and_incomplete_observation(self):
        value = sample()
        value["expected"]["runtime"][0]["size"] += 1
        self.blocked(value, "EXPECTED_PIN_MISMATCH")
        value = sample()
        value["observed_complete"] = False
        self.blocked(value, "OBSERVATION_INCOMPLETE")

    def test_duplicate_alias_and_parent_collision(self):
        for names, reason in ((["a", "a"], "FILE_ALIAS"),
                              (["a", "A"], "FILE_ALIAS"),
                              (["dir/a", "DIR/b"], "PATH_ALIAS"),
                              (["a", "a/b"], "FILE_PARENT_CONFLICT")):
            value = sample()
            value["observed"]["runtime"] = [row(name, b"x") for name in names]
            self.blocked(value, reason)

    def test_cross_manifest_alias_is_changed(self):
        value = sample()
        value["observed"]["runtime"][0]["path"] = "APP.BIN"
        result = rm.check(value)
        self.assertEqual(result["status"], "DIFFERENT")
        self.assertEqual(result["runtime"]["changed"], 1)

    def test_unsupported_paths(self):
        for name in ("../a", "/a", "a//b", "a/..", "NUL.txt", ".git/config"):
            value = sample()
            value["observed"]["runtime"] = [row(name, b"x")]
            with self.assertRaises(rm.PlanError):
                rm.check(value)

    def test_bad_types_and_limits(self):
        value = sample()
        value["observed"]["runtime"][0]["size"] = True
        self.blocked(value, "FILE_RECORD_INVALID")
        value = sample()
        value["observed"]["runtime"] = [row(str(i), b"") for i in range(rm.MAX_FILES + 1)]
        self.blocked(value, "FILE_LIST_INVALID")
        value = sample()
        value["observed"]["recovery"] = None
        self.blocked(value, "RECOVERY_INVALID")

    def test_actual_temporary_files_observed_separately(self):
        value = sample()
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payloads = {"runtime": {"app.bin": b"one", "cfg/data": b"two"},
                        "recovery": {"src/app": b"source", "README.md": b"docs"}}
            for domain, files in payloads.items():
                target = root / domain
                target.mkdir()
                for name, data in files.items():
                    path = target / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                value["observed"][domain] = [
                    row(p.relative_to(target).as_posix(), p.read_bytes())
                    for p in target.rglob("*") if p.is_file()]
            self.assertEqual(rm.check(value)["status"], "SUPPLIED_MANIFESTS_MATCH")
            (root / "recovery" / "src" / "app").write_bytes(b"changed")
            target = root / "recovery"
            value["observed"]["recovery"] = [
                row(p.relative_to(target).as_posix(), p.read_bytes())
                for p in target.rglob("*") if p.is_file()]
            self.assertEqual(rm.check(value)["status"], "DIFFERENT")

    def test_cli_status_and_redaction(self):
        def invoke(raw):
            run = subprocess.run([sys.executable, "-B", str(SCRIPTS / "recovery_manifest.py")],
                                 input=raw, capture_output=True, timeout=15, check=False)
            return run.returncode, json.loads(run.stdout)
        value = sample()
        self.assertEqual(invoke(json.dumps(value).encode())[0], 0)
        value["observed"]["runtime"].pop()
        code, result = invoke(json.dumps(value).encode())
        self.assertEqual(code, 1)
        self.assertNotIn("app.bin", json.dumps(result))
        self.assertNotIn(value["expected_sha256"], json.dumps(result))
        for raw, reason in ((b'{"x":1,"x":2}', "DUPLICATE_KEY"),
                            (b"{", "INPUT_INVALID"),
                            (b" "*(rm.MAX_INPUT+1), "INPUT_LIMIT")):
            code, result = invoke(raw)
            self.assertEqual(code, 2)
            self.assertEqual(result["reason"], reason)
            self.assertFalse(result["deletion_authorized"])


if __name__ == "__main__":
    unittest.main()
