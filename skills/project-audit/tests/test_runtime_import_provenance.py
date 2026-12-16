"""Synthetic CPython import witness: source bytes alone do not prove execution."""
import hashlib
import json
import os
from pathlib import Path
import py_compile
import subprocess
import sys
import tempfile
import unittest

OLD = b"from dataclasses import dataclass\n@dataclass\nclass Position:\n    value: int = 1\n"
NEW = b"from dataclasses import dataclass\n@dataclass\nclass Position:\n    value: int = 2\n"
STAMP = 1700000000
PROBE = """
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import fixture_module as m
print(json.dumps({"value": m.Position().value,
                  "source_sha256": hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()}))
"""


@unittest.skipUnless(sys.implementation.name == "cpython", "CPython cache semantics")
class RuntimeImportProvenanceTests(unittest.TestCase):
    def test_source_pin_can_match_stale_loaded_bytecode(self):
        self.assertNotEqual(OLD, NEW)
        self.assertEqual(len(OLD), len(NEW))
        pin = hashlib.sha256(NEW).hexdigest()
        modes = (
            (py_compile.PycInvalidationMode.TIMESTAMP, (1, 1, 2)),
            (py_compile.PycInvalidationMode.CHECKED_HASH, (2, 2, 2)),
            (py_compile.PycInvalidationMode.UNCHECKED_HASH, (1, 2, 2)),
        )
        with tempfile.TemporaryDirectory() as temp:
            for mode, expected_values in modes:
                root = Path(temp) / mode.name
                root.mkdir()
                path = root / "fixture_module.py"
                path.write_bytes(OLD)
                os.utime(path, (STAMP, STAMP))
                cache = root / "__pycache__" / f"fixture_module.{sys.implementation.cache_tag}.pyc"
                py_compile.compile(str(path), cfile=str(cache), doraise=True,
                                   optimize=0, invalidation_mode=mode)
                old_stat = path.stat()
                original_cache = cache.read_bytes()
                path.write_bytes(NEW)
                os.utime(path, (STAMP, STAMP))
                self.assertEqual((path.stat().st_size, path.stat().st_mtime_ns),
                                 (old_stat.st_size, old_stat.st_mtime_ns))
                fresh_cache = root / "empty-cache"
                variants = (
                    ("default", []),
                    ("hash-always", ["--check-hash-based-pycs", "always"]),
                    ("fresh-prefix", ["-X", f"pycache_prefix={fresh_cache}"]),
                )
                for (variant, flags), expected in zip(variants, expected_values):
                    with self.subTest(mode=mode.name, variant=variant):
                        # -I/-S isolate this synthetic fixture from user/site imports;
                        # -B prevents new cache writes but not existing cache reads.
                        completed = subprocess.run(
                            [sys.executable, "-I", "-S", "-B", *flags,
                             "-c", PROBE, str(root)],
                            capture_output=True, text=True, timeout=30, check=False)
                        self.assertEqual(completed.returncode, 0, completed.stderr)
                        self.assertEqual(json.loads(completed.stdout),
                                         {"value": expected, "source_sha256": pin})
                        self.assertEqual(cache.read_bytes(), original_cache)
                        self.assertFalse(fresh_cache.exists())


if __name__ == "__main__":
    unittest.main()
