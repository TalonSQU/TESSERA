import hashlib
import io
import json
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import archive_verification as av


def sha(data):
    return hashlib.sha256(data).hexdigest()


def row(name, data):
    return {"path": name, "size": len(data), "sha256": sha(data)}


class ArchiveVerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / "backup.zip"
        self.manifest = self.root / "manifest.json"

    def prepare(self, entries, rows=None, compression=zipfile.ZIP_DEFLATED):
        if rows is None:
            rows = [row(name, data) for name, data in entries]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.archive, "w", compression=compression) as z:
                for name, data in entries:
                    z.writestr(name, data)
        self.manifest.write_bytes(json.dumps(rows).encode())
        return sha(self.archive.read_bytes()), sha(self.manifest.read_bytes())

    def run_verify(self, pins):
        return av.verify(self.archive, self.manifest, *pins)

    def test_exact_streamed_content_with_directories(self):
        pins = self.prepare([("cfg/", b""), ("cfg/data", b"a" * 200000), ("app", b"b")],
                            [row("app", b"b"), row("cfg/data", b"a" * 200000)])
        result = self.run_verify(pins)
        self.assertEqual((result["status"], result["files"], result["payload_bytes"]),
                         ("ARCHIVE_BYTES_MATCH", 2, 200001))
        self.assertFalse(result["deletion_authorized"])
        self.assertEqual(result["restore_semantics"], "NOT_VERIFIED")

    def test_both_pins_required(self):
        pins = self.prepare([("file", b"x")])
        for bad in (("b" * 64, pins[1]), (pins[0], "b" * 64)):
            with self.assertRaises(av.PlanError):
                self.run_verify(bad)

    def test_missing_extra_changed_and_alias(self):
        expected = [row("dir/file", b"abc")]
        for entries in ([], [("dir/file", b"abc"), ("extra", b"x")],
                        [("dir/file", b"abd")], [("DIR/file", b"abc")],
                        [("dir/file", b"abc"), ("dir/file", b"abc")]):
            with self.subTest(entries=entries), self.assertRaises(av.PlanError):
                self.run_verify(self.prepare(entries, expected))

    def test_unsafe_paths_and_unexpected_directories(self):
        for name in ("../escape", "/absolute", "dir/../file", "dir\\file", ".git/x", "unused/"):
            with self.subTest(name=name), self.assertRaises(av.PlanError):
                self.run_verify(self.prepare([(name, b"")], [row("file", b"")]))

    def test_symlink_and_special_entries_rejected(self):
        for mode in (stat.S_IFLNK, stat.S_IFIFO, stat.S_IFDIR):
            info = zipfile.ZipInfo("file")
            info.create_system = 3
            info.external_attr = (mode | 0o777) << 16
            with self.subTest(mode=mode), self.assertRaises(av.PlanError):
                self.run_verify(self.prepare([(info, b"x")], [row("file", b"x")]))

    def test_crc_failure_even_with_recomputed_archive_pin(self):
        pins = self.prepare([("file", b"unique payload")], compression=zipfile.ZIP_STORED)
        data = self.archive.read_bytes().replace(b"unique payload", b"broken payload", 1)
        self.archive.write_bytes(data)
        with self.assertRaisesRegex(av.PlanError, "MEMBER_CRC"):
            self.run_verify((sha(data), pins[1]))

    def test_forged_short_size_cannot_hide_decompressed_suffix(self):
        pins = self.prepare([("file", b"abcSECRET")], [row("file", b"abc")])
        data = bytearray(self.archive.read_bytes())
        central = data.index(b"PK\x01\x02")
        import zlib
        for crc_offset, size_offset in ((14, 22), (central + 16, central + 24)):
            struct.pack_into("<L", data, crc_offset, zlib.crc32(b"abc"))
            struct.pack_into("<L", data, size_offset, 3)
        self.archive.write_bytes(data)
        with self.assertRaisesRegex(av.PlanError, "MEMBER_SIZE"):
            self.run_verify((sha(data), pins[1]))

    def test_streaming_data_descriptor_and_local_header(self):
        class NonSeekable(io.BytesIO):
            def seek(self, *args):
                raise OSError("not seekable")

        output = NonSeekable()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("file", b"abc")
        data = output.getvalue()
        self.archive.write_bytes(data)
        self.manifest.write_bytes(json.dumps([row("file", b"abc")]).encode())
        pins = sha(data), sha(self.manifest.read_bytes())
        self.assertEqual(self.run_verify(pins)["files"], 1)
        damaged = bytearray(data)
        damaged[damaged.index(b"PK\x07\x08") + 4] ^= 1
        self.archive.write_bytes(damaged)
        with self.assertRaisesRegex(av.PlanError, "DATA_DESCRIPTOR"):
            self.run_verify((sha(damaged), pins[1]))

    def test_untrusted_size_and_truncated_directory(self):
        pins = self.prepare([("file", b"x")], [row("file", b"xx")])
        with self.assertRaisesRegex(av.PlanError, "MEMBER_SIZE"):
            self.run_verify(pins)
        data = self.archive.read_bytes()[:-3]
        self.archive.write_bytes(data)
        with self.assertRaises(av.PlanError):
            self.run_verify((sha(data), pins[1]))

    def test_manifest_alias_and_duplicate_json_key(self):
        pins = self.prepare([("file", b"x")], [row("file", b"x"), row("FILE", b"x")])
        with self.assertRaises(av.PlanError):
            self.run_verify(pins)
        raw = b'[{"path":"file","path":"other","size":1,"sha256":"x"}]'
        self.manifest.write_bytes(raw)
        with self.assertRaisesRegex(av.PlanError, "DUPLICATE_KEY"):
            self.run_verify((pins[0], sha(raw)))

    def test_cli_reports_no_paths_and_never_extracts(self):
        pins = self.prepare([("private/file", b"x")])
        proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / "archive_verification.py"),
                               "--archive", str(self.archive), "--manifest", str(self.manifest),
                               "--archive-sha256", pins[0], "--manifest-sha256", pins[1]],
                              capture_output=True, text=True, check=True)
        self.assertNotIn("private", proc.stdout)
        self.assertEqual(set(p.name for p in self.root.iterdir()), {"backup.zip", "manifest.json"})


if __name__ == "__main__":
    unittest.main()
