import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "screen_names.py"
sys.path.insert(0, str(SCRIPT.parent))
import screen_names as s


def name(technical, display):
    return {"technical_id": technical, "display_name": display}


def fixture(reserved=(), candidates=(), complete=True):
    return {"schema_version": 1, "snapshot_complete": complete,
            "snapshot_ref": "independent fixture", "reserved": list(reserved),
            "candidates": list(candidates)}


class NamingTests(unittest.TestCase):
    def test_clear_is_advisory_only(self):
        r = s.screen(fixture([name("existing", "Existing")], [name("new-tool", "Новый инструмент")]))
        self.assertEqual(r["status"], "NO_COLLISION_IN_SUPPLIED_SNAPSHOT")
        self.assertFalse(r["authorization_granted"])
        for key in ("snapshot_authenticity", "external_availability", "confusable_screening",
                    "legal_clearance", "owner_approval"):
            self.assertEqual(r[key], "NOT_VERIFIED")

    def test_existing_normalization(self):
        r = s.screen(fixture([name("ＦＯＯ", "Café"), name("other", "Straße")],
                             [name("foo", "CAFE\u0301"), name("third", "STRASSE")]))
        self.assertEqual(r["status"], "REVIEW_REQUIRED")
        self.assertEqual(r["candidates"][0]["existing_technical"], 1)
        self.assertEqual(r["candidates"][0]["existing_display"], 1)
        self.assertEqual(r["candidates"][1]["existing_display"], 1)

    def test_shortlist_collisions(self):
        r = s.screen(fixture(candidates=[name("same", "Example  label"), name("same", "Other"),
                                         name("another", "example label")]))
        self.assertEqual([x["shortlist_technical"] for x in r["candidates"]], [1, 1, 0])
        self.assertEqual([x["shortlist_display"] for x in r["candidates"]], [1, 0, 1])
        self.assertTrue(all(x["status"] == "COLLISION_IN_SUPPLIED_NAMES" for x in r["candidates"]))

    def test_invalid_slug_and_device(self):
        for value in ("A", "two--words", "-start", "end-", "a" * 65, "a/b", "con", "com9", "lpt1", "тест"):
            with self.subTest(value=value):
                r = s.screen(fixture(candidates=[name(value, "Label")]))
                self.assertEqual(r["candidates"][0]["status"], "INVALID_PORTABLE_ID")

    def test_valid_boundaries(self):
        for value in ("a", "a" * 64, "tool-2", "com10", "aux-tool"):
            self.assertTrue(s.slug_valid(value))

    def test_incomplete_is_never_clear(self):
        r = s.screen(fixture(candidates=[name("new", "New")], complete=False))
        self.assertEqual(r["status"], "REVIEW_REQUIRED")
        self.assertEqual(r["candidates"][0]["status"], "INCOMPLETE_SNAPSHOT")
        r = s.screen(fixture([name("new", "Old")], [name("new", "New")], False))
        self.assertEqual(r["candidates"][0]["status"], "COLLISION_IN_SUPPLIED_NAMES")

    def test_duplicate_observation_rejected(self):
        row = name("existing", "Existing")
        with self.assertRaisesRegex(s.InputError, "DUPLICATE_RESERVED_ROW"):
            s.screen(fixture([row, row], [name("new", "New")]))

    def test_control_and_bad_schema(self):
        for value in ("", " ", " padded", "label\u202e", "label\nx", None, 1, "a" * 129):
            with self.subTest(value=value), self.assertRaises(s.InputError):
                s.screen(fixture(candidates=[name("valid", value)]))
        for value in (True, 2, "1"):
            with self.assertRaises(s.InputError):
                s.screen({**fixture(candidates=[name("valid", "Label")]), "schema_version": value})
        with self.assertRaises(s.InputError):
            s.screen(fixture(candidates=[]))

    def test_limits(self):
        with self.assertRaisesRegex(s.InputError, "RESERVED_LIMIT"):
            s.screen(fixture([name("old", "Old")] * (s.MAX_RESERVED + 1), [name("new", "New")]))
        with self.assertRaisesRegex(s.InputError, "CANDIDATE_LIMIT"):
            s.screen(fixture(candidates=[name("new", "New")] * (s.MAX_CANDIDATES + 1)))

    def test_cli_and_redaction(self):
        def run(raw):
            proc = subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                  capture_output=True, check=False)
            self.assertEqual(proc.stderr, b"")
            self.assertNotIn(b"private-evidence", proc.stdout)
            self.assertNotIn(b"private-name", proc.stdout)
            return proc.returncode, json.loads(proc.stdout)
        data = fixture(candidates=[name("private-name", "Private Name")])
        data["snapshot_ref"] = "private-evidence"
        self.assertEqual(run(json.dumps(data).encode())[0], 0)
        data["snapshot_complete"] = False
        self.assertEqual(run(json.dumps(data).encode())[0], 1)
        for raw in (b'{"schema_version":1,"schema_version":1}', b"x", b"\xff",
                    b" " * (s.MAX_BYTES + 1)):
            self.assertEqual(run(raw)[0], 2)


if __name__ == "__main__":
    unittest.main()
