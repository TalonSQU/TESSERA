import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import checkout_assurance as check


def fixture(mode="online_payment"):
    snapshot = "a" * 40
    cases = check.COMMON + (check.PAYMENT if mode == "online_payment" else ())
    return {"schema_version": 1, "snapshot": snapshot, "mode": mode,
            "observations": {case: {"snapshot": snapshot, "result": "PASS", "evidence": "synthetic:" + case}
                             for case in cases}}


class CheckoutTests(unittest.TestCase):
    def test_modes(self):
        for mode, count in (("manual_order", 4), ("online_payment", 7)):
            with self.subTest(mode=mode):
                result = check.evaluate(fixture(mode))
                self.assertEqual(result["status"], "PASS_RECORDED")
                self.assertEqual(len(result["cases"]), count)
                self.assertFalse(result["release_authorized"])

    def test_missing_stale_and_empty(self):
        data = fixture()
        del data["observations"]["order_review"]
        data["observations"]["server_recalculates"]["snapshot"] = "b" * 40
        data["observations"]["invalid_input"]["evidence"] = ""
        result = check.evaluate(data)
        self.assertEqual(result["status"], "NOT_VERIFIED")
        self.assertEqual(result["cases"]["server_recalculates"], "STALE")
        self.assertEqual(result["cases"]["order_review"], "NOT_VERIFIED")

    def test_failure_dominates_unknown(self):
        data = fixture()
        data["observations"]["payment_replay"]["result"] = "FAIL"
        del data["observations"]["order_review"]
        self.assertEqual(check.evaluate(data)["status"], "FAIL_RECORDED")

    def test_invalid_inputs(self):
        for change in ({"schema_version": True}, {"mode": "unknown"}, {"snapshot": "main"},
                       {"observations": {"extra": {}}}, {"extra": 1}):
            with self.subTest(change=change):
                data = fixture()
                data.update(change)
                with self.assertRaises(ValueError):
                    check.evaluate(data)
        data = fixture("manual_order")
        data["observations"]["payment_replay"] = copy.deepcopy(data["observations"]["order_review"])
        with self.assertRaises(ValueError):
            check.evaluate(data)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.json"
            command = [sys.executable, "-B", str(Path(check.__file__)), "--input", str(path)]
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            data = fixture()
            data["observations"]["order_review"]["result"] = "FAIL"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            path.write_text('{"x":1,"x":2}', encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)
            path.write_bytes(b" " * (check.LIMIT + 1))
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
