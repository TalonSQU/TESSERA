import hashlib
import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "adoption_plan.py"
sys.path.insert(0, str(SCRIPT.parent))
import adoption_plan as p


def fixture(stage="EXPERIMENT"):
    return {"schema_version": 1, "stage": stage, "as_of": "2026-12-17T12:00:00Z",
            "baseline_sha256": "a" * 64, "candidate_sha256": "b" * 64, "context_sha256": "c" * 64}


class AdoptionPlanTests(unittest.TestCase):
    def test_exact_common_criteria(self):
        r = p.make_plan(fixture())
        self.assertEqual(r["status"], "PLAN_PREPARED")
        self.assertEqual(r["register"]["evidence"], [])
        self.assertEqual([x["id"] for x in r["register"]["criteria"]], list(p.COMMON))
        self.assertEqual(len(p.COMMON), 9)
        self.assertTrue(all(x["id"] == x["scope"] and x["evidence_ids"] == [] for x in r["register"]["criteria"]))
        self.assertFalse(r["authorization_granted"])
        self.assertEqual(r["acceptance"], "NOT_VERIFIED")
        self.assertEqual(r["execution"], "NOT_RUN")

    def test_integration_adds_required_checks(self):
        r = p.make_plan(fixture("INTEGRATION"))
        self.assertEqual([x["id"] for x in r["register"]["criteria"]], list(p.COMMON + p.INTEGRATION))
        self.assertEqual(len(r["register"]["criteria"]), 12)
        self.assertNotEqual(r["register"]["snapshot"]["fingerprint"],
                            p.make_plan(fixture())["register"]["snapshot"]["fingerprint"])

    def test_exact_fingerprint_and_order(self):
        data = fixture()
        r = p.make_plan(data)
        independent = hashlib.sha256(json.dumps(r["subject"], sort_keys=True, ensure_ascii=True,
                                                separators=(",", ":")).encode("ascii")).hexdigest()
        self.assertEqual(r["register"]["snapshot"]["fingerprint"], independent)
        self.assertEqual(r["register"]["snapshot"]["id"], "adoption-" + independent)
        self.assertEqual(p.make_plan(dict(reversed(list(data.items())))), r)

    def test_each_identity_changes_scope(self):
        base = p.make_plan(fixture())["register"]["snapshot"]["fingerprint"]
        for key in p.DIGESTS:
            with self.subTest(key=key):
                r = p.make_plan({**fixture(), key: "d" * 64})
                self.assertNotEqual(r["register"]["snapshot"]["fingerprint"], base)

    def test_observation_cutoff_is_not_subject(self):
        a = p.make_plan(fixture())["register"]["snapshot"]
        b = p.make_plan({**fixture(), "as_of": "2026-12-18T12:00:00Z"})["register"]["snapshot"]
        self.assertEqual(a["fingerprint"], b["fingerprint"])
        self.assertNotEqual(a["as_of"], b["as_of"])

    def test_invalid_digest_values(self):
        for value in (None, True, "0" * 64, "A" * 64, "a" * 63, "z" * 64):
            with self.subTest(value=value), self.assertRaisesRegex(p.PlanError, "DIGEST_INVALID"):
                p.make_plan({**fixture(), "candidate_sha256": value})

    def test_schema_and_stage(self):
        for extra in ({"stage": "ADOPT"}, {"stage": []}, {"schema_version": True}, {"evidence": []}):
            with self.subTest(extra=extra), self.assertRaises(p.PlanError):
                p.make_plan({**fixture(), **extra})
        data = fixture()
        del data["baseline_sha256"]
        with self.assertRaises(p.PlanError):
            p.make_plan(data)

    def test_invalid_timestamp(self):
        for value in ("2026-02-30T12:00:00Z", "2026-12-17T12:00:00+00:00", "2026-12-17", None):
            with self.subTest(value=value), self.assertRaisesRegex(p.PlanError, "TIME_INVALID"):
                p.make_plan({**fixture(), "as_of": value})

    def test_cli_and_bounded_input(self):
        def run(raw):
            r = subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw, capture_output=True, check=False)
            self.assertEqual(r.stderr, b"")
            self.assertNotIn(b"PRIVATE_INPUT", r.stdout)
            return r.returncode, json.loads(r.stdout)
        self.assertEqual(run(json.dumps(fixture()).encode())[0], 0)
        for raw in (b'{"schema_version":1,"schema_version":1}', b"PRIVATE_INPUT", b"\xff", b" " * (p.MAX_BYTES + 1)):
            code, result = run(raw)
            self.assertEqual(code, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertFalse(result["authorization_granted"])


if __name__ == "__main__":
    unittest.main()
