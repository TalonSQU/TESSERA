import hashlib
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import archive_restore_exercise as exercise


def sha(data):
    return hashlib.sha256(data).hexdigest()


class RestoreExerciseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.scratch = self.root / "scratch"
        self.scratch.mkdir()
        self.archive = self.root / "input.zip"
        self.manifest = self.root / "manifest.json"
        self.files = {"config/app.txt": b"alpha", "data.bin": b"beta" * 20000}
        with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for name, data in self.files.items():
                z.writestr(name, data)
        self.manifest.write_text(json.dumps([dict(path=n, size=len(b), sha256=sha(b))
                                             for n, b in self.files.items()]), encoding="utf-8")
        self.pins = sha(self.archive.read_bytes()), sha(self.manifest.read_bytes())

    def run_exercise(self, pins=None, reserve=0):
        return exercise.exercise(self.archive, self.manifest, *(pins or self.pins), self.scratch, reserve)

    def test_restore_reopens_and_compares_bytes_without_overwrite(self):
        keep = self.scratch / "existing.txt"
        keep.write_bytes(b"keep")
        result = self.run_exercise()
        self.assertEqual(result["status"], "RESTORED_BYTES_MATCH")
        self.assertEqual(result["restore_semantics"], "NOT_VERIFIED")
        self.assertFalse(result["deletion_authorized"])
        dest = self.scratch / result["exercise_directory"]
        for name, data in self.files.items():
            self.assertEqual((dest / name).read_bytes(), data)
        self.assertEqual(keep.read_bytes(), b"keep")
        self.assertNotEqual(self.run_exercise()["exercise_directory"], result["exercise_directory"])

    def test_invalid_pin_and_budget_do_not_create_output(self):
        for result in (self.run_exercise(("a" * 64, self.pins[1])), self.run_exercise(reserve=2**63-1),
                       self.run_exercise(reserve=-1)):
            self.assertEqual(result["status"], "BLOCKED")
            self.assertIsNone(result["exercise_directory"])
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_interruption_retains_partial_evidence(self):
        original = exercise.av.member_digest
        def interrupted(source, archive, entry, limit, sink=None):
            if sink is not None and entry.filename == "data.bin":
                raise OSError("simulated interruption")
            return original(source, archive, entry, limit, sink)
        with patch.object(exercise.av, "member_digest", side_effect=interrupted):
            result = self.run_exercise()
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(result["partial_artifacts_retained"])
        dest = self.scratch / result["exercise_directory"]
        self.assertEqual((dest / "config/app.txt").read_bytes(), b"alpha")
        self.assertFalse(result["deletion_authorized"])

    def test_sparse_attempt_preserves_zero_bytes_and_reports_measurement(self):
        data = b"A" + b"\0" * (3 * exercise.av.CHUNK) + b"B" + b"\0" * exercise.av.CHUNK
        with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("sparse.bin", data)
        self.manifest.write_text(json.dumps([dict(path="sparse.bin", size=len(data), sha256=sha(data))]),
                                 encoding="utf-8")
        pins = sha(self.archive.read_bytes()), sha(self.manifest.read_bytes())
        result = exercise.exercise(self.archive, self.manifest, *pins, self.scratch, 0, sparse=True)
        self.assertEqual(result["status"], "RESTORED_BYTES_MATCH")
        self.assertTrue(result["sparse_requested"])
        self.assertEqual((self.scratch / result["exercise_directory"] / "sparse.bin").read_bytes(), data)
        self.assertTrue(result["observed_allocated_bytes"] is None or result["observed_allocated_bytes"] >= 0)
        self.assertEqual(result["restore_semantics"], "NOT_VERIFIED")

    def test_budget_is_rechecked_between_files(self):
        observations = [SimpleNamespace(free=1000000), SimpleNamespace(free=1000000),
                        SimpleNamespace(free=0)]
        with patch.object(exercise.shutil, "disk_usage", side_effect=observations):
            result = self.run_exercise()
        self.assertEqual(result["status"], "BLOCKED")
        self.assertTrue(result["partial_artifacts_retained"])
        dest = self.scratch / result["exercise_directory"]
        self.assertEqual((dest / "config/app.txt").read_bytes(), b"alpha")
        self.assertFalse((dest / "data.bin").exists())

    def test_archive_changed_after_preflight_is_refused(self):
        original = exercise.av.verify
        def changed(*args):
            result = original(*args)
            self.archive.write_bytes(b"changed")
            return result
        with patch.object(exercise.av, "verify", side_effect=changed):
            result = self.run_exercise()
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIsNone(result["exercise_directory"])
        self.assertEqual(list(self.scratch.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
